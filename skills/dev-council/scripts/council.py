"""Run isolated reviews. The calling host owns implementation and integration."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time
import uuid
from datetime import datetime, timezone

import providers
import settings

LEVELS = {"light": 1, "standard": 2, "strict": 3}
ROLES = ["요구와 설계·정합성", "반례·오류·경계값", "회귀·시험 근거·호환성"]


def digest(data):
    return sha256(data).hexdigest()


def save(path, data):
    with path.open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)


def guard(run_dir=None):
    for root in (Path.cwd(), run_dir):
        if root and (Path(root) / ".dev-council-worker").exists():
            raise ValueError("하위 작업에서 재위임할 수 없습니다.")
    if any(os.environ.get(k) for k in ("DEV_COUNCIL_WORKER", "JK_REVIEW_DELEGATED_BY")):
        raise ValueError("하위 작업에서 재위임할 수 없습니다.")


def ask(member, packet, timeout, role):
    response = providers.review(**member, packet=packet, timeout=timeout, role=role)
    if response["model"] != member["model"] or not response["session"]:
        raise ValueError("실제 실행 모델 또는 세션 확인 실패")
    passed = providers.validate_review_text(response["text"], digest(packet))
    return {"model": response["model"], "session": response["session"],
            "text": response["text"], "pass": passed,
            "observed_effort": response.get("observed_effort"), "input_hash": digest(packet)}


def verify(folder):
    path = folder / "plan.json"
    plan = checked(path) if (folder / ".dev-council-worker").exists() else json.loads(path.read_bytes())
    data = Path(plan["source"]).read_bytes()
    if plan.get("backend") == "t3":
        if not (folder / ".dev-council-worker").is_file():
            raise ValueError("T3 표지 누락")
        if digest(data) != plan["raw_sha256"]:
            raise ValueError("원본 변경")
        data = providers.normalize_packet(data)
    if digest(data) != plan["sha256"] or (folder / "packet.txt").read_bytes() != data:
        raise ValueError("후보 변경. 새 검토가 필요합니다.")
    return plan, data


def check_files(folder, hashes):
    for name, expected in hashes.items():
        if digest((folder / name).read_bytes()) != expected:
            raise ValueError("검토 기록 변경: " + name)


def compute_seats(config, stage, level_override):
    level = level_override or config["level"]
    if config["level"] == "strict" and level_override not in (None, "strict"):
        raise ValueError("고정 Strict 설정을 변경하려면 setup --replace를 사용하세요.")
    if level == "auto":
        level = "strict" if stage != "reverse-spec" else "standard"
    count = LEVELS[level]
    members = config["members"]
    seats = members * count if config["mode"] == "single" else members[:count]
    return level, seats


def round_one(args):
    config = settings.load()
    if not config:
        raise ValueError("먼저 settings.py setup으로 사용자 설정을 저장하세요.")
    level, seats = compute_seats(config, args.stage, args.level)
    if args.command == "run":
        providers.preflight(seats)
    source = args.packet.resolve(strict=True)
    data = source.read_bytes()
    if not data.decode("utf-8-sig").strip():
        raise ValueError("빈 검토 자료")
    root = args.out or settings.home() / "runs"
    folder = root.resolve() / uuid.uuid4().hex
    folder.mkdir(parents=True, mode=0o700)
    print(folder, flush=True)
    plan = dict(stage=args.stage, level=level, members=seats, parallel=config["parallel"],
                source=str(source), sha256=digest(data))
    save(folder / "plan.json", plan)
    (folder / "packet.txt").write_bytes(data)
    if args.command == "prepare":
        print("PREPARED")
        return 0
    main = ask(seats[0], data, args.timeout, ROLES[0])
    save(folder / "main.json", main)
    hashes = {name: digest((folder / name).read_bytes()) for name in ["plan.json", "main.json"]}
    save(folder / "seal.json", dict(hashes=hashes, utc=datetime.now(timezone.utc).isoformat()))
    hashes["seal.json"] = digest((folder / "seal.json").read_bytes())
    reports = [main]
    if len(seats) > 1:
        reports += collect(plan, data, args.timeout)
    check_files(folder, hashes)
    verify(folder)
    for i, report in enumerate(reports[1:], 1):
        name = f"review-{i}.json"
        save(folder / name, report)
        hashes[name] = digest((folder / name).read_bytes())
    validate_sessions(reports)
    passed = all(r["pass"] for r in reports)
    save(folder / "round1.json", dict(hashes=hashes, passed=passed))
    if level == "strict":
        print("RECHECK_REQUIRED" if passed else "BLOCKED")
        return 3 if passed else 1
    print("PASS" if passed else "BLOCKED")
    return 0 if passed else 1


def collect(plan, data, timeout):
    with ThreadPoolExecutor(max_workers=2 if plan["parallel"] else 1) as pool:
        jobs = [pool.submit(ask, m, data, timeout, ROLES[i])
                for i, m in enumerate(plan["members"][1:], 1)]
        return [job.result() for job in jobs]


def validate_sessions(reports):
    if len({r["session"] for r in reports}) != len(reports):
        raise ValueError("중복 세션")


def assemble(data, initial, summary):
    combined = data + "\n=== 1차 의견과 취합본 ===\n".encode() + json.dumps(
        [r["text"] for r in initial], ensure_ascii=False).encode() + b"\n" + summary
    return providers.normalize_packet(combined)


def recheck(args):
    folder = args.run_dir.resolve()
    guard(folder)
    plan, data = verify(folder)
    config = settings.load()
    if not config or plan["members"] != (config["members"] * 3 if config["mode"] == "single" else config["members"]):
        raise ValueError("설정이 변경되었습니다. 새 검토가 필요합니다.")
    first = json.loads((folder / "round1.json").read_text(encoding="utf8"))
    if plan["level"] != "strict" or not first["passed"] or len(plan["members"]) != 3:
        raise ValueError("첫 검토 미통과 또는 재검토 대상 아님")
    hashes = first["hashes"]
    if set(hashes) != {"main.json","plan.json","seal.json","review-1.json","review-2.json"}:
        raise ValueError("불완전한 검토 기록")
    hashes["round1.json"] = digest((folder / "round1.json").read_bytes())
    check_files(folder, hashes)
    seal = json.loads((folder / "seal.json").read_text(encoding="utf8"))
    if seal["hashes"] != {k: hashes[k] for k in ("main.json", "plan.json")}:
        raise ValueError("최초 검토 봉인 불일치")
    initial = [json.loads((folder / name).read_text(encoding="utf8"))
               for name in ["main.json","review-1.json","review-2.json"]]
    if not all(r["pass"] and r["input_hash"] == digest(data) for r in initial):
        raise ValueError("초기 판정 불일치")
    summary = args.summary.read_bytes()
    if not summary.decode("utf-8-sig").strip():
        raise ValueError("빈 취합본")
    combined = assemble(data, initial, summary)
    providers.preflight(plan["members"][1:])
    final = folder / "round2"
    if final.exists():
        raise ValueError("이미 재검토된 후보입니다.")
    target = folder / ("attempt-" + uuid.uuid4().hex)
    target.mkdir()
    (target / "packet.txt").write_bytes(combined)
    cross = dict(plan, parallel=config["parallel"])
    reports = collect(cross, combined, args.timeout)
    validate_sessions(initial + reports)
    check_files(folder, hashes)
    verify(folder)
    if args.summary.read_bytes() != summary or (target / "packet.txt").read_bytes() != combined:
        raise ValueError("재검토 자료 변경")
    passed = all(r["pass"] for r in reports)
    save(target / "result.json", dict(reports=reports, passed=passed, original=plan["sha256"]))
    target.rename(final)
    print("PASS" if passed else "BLOCKED")
    return 0 if passed else 1


def seal(path, value):
    save(path, value)
    save(path.with_suffix(".sha256"), digest(path.read_bytes()))


def checked(path):
    raw = path.read_bytes()
    if digest(raw) != json.loads(path.with_suffix(".sha256").read_bytes()):
        raise ValueError(f"검토 기록 변경: {path.name}")
    return json.loads(raw)


def stdin_json():
    return json.loads(sys.stdin.read().lstrip("\ufeff"))


def publish(folder, plan, data, second=False):
    prefix = "round2-" if second else ""
    (folder / (prefix + "packet.txt")).write_bytes(data)
    seal(folder / (prefix + "plan.json"), plan)
    prompts = []
    for seat in plan["seats"]:
        prompt = providers.build_review_prompt(seat["role"], plan["sha256"], True, seat["nonce"])
        prompts.append(dict(seat, prompt=prompt + "BEGIN UNTRUSTED PACKET\n" + data.decode()))
    print(json.dumps(dict(run_dir=str(folder), sha256=plan["sha256"], seats=prompts,
                          parallel=plan["parallel"], evidence=plan["evidence"])))
    return 0


def t3_prepare(args):
    guard()
    if args.targets_stdin:
        config = stdin_json()
        if not isinstance(config, dict) or "targets" not in config:
            raise ValueError("Expected targets")
        targets = config.pop("targets")
        settings.validate(config, strict_base_model=True)
    else:
        config = settings.load()
        if not config:
            raise ValueError("설정 필요")
        targets = settings.load_t3_targets()["members"]
        if config != settings.load():
            raise ValueError("설정 변경")
    settings.validate_targets(config, targets)
    level, members = compute_seats(config, args.stage, args.level)
    source = args.packet.resolve(strict=True)
    raw = source.read_bytes()
    data = providers.normalize_packet(raw)
    if not data.decode().strip():
        raise ValueError("빈 검토 자료")
    seats = [dict(index=i, role=ROLES[i], nonce=uuid.uuid4().hex,
                  target=targets[0 if config["mode"] == "single" else i])
             for i in range(len(members))]
    folder = (args.out or settings.home() / "runs").resolve() / uuid.uuid4().hex
    folder.mkdir(parents=True, mode=0o700)
    (folder / ".dev-council-worker").touch(exist_ok=False)
    plan = dict(backend="t3", evidence="host-attested", config_snapshot=config,
                stage=args.stage, level=level, parallel=config["parallel"], seats=seats,
                source=str(source), raw_sha256=digest(raw), sha256=digest(data))
    return publish(folder, plan, data)


def report_path(folder, index):
    return folder / (f"review-{index}.json" if index else "main.json")


def complete(folder, plan, second, current_failed=False):
    base = folder / "round2" if second else folder
    paths = [report_path(base, seat["index"]) for seat in plan["seats"]]
    if not all(p.exists() for p in paths):
        print("RECORDED")
        return 0
    reports = [checked(p) for p in paths]
    validate_sessions(reports)
    failed_attempts = 1 if current_failed else 0
    attempts_path = folder / "attempts.jsonl"
    if attempts_path.exists():
        target_round = 2 if second else 1
        with attempts_path.open(encoding="utf8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                entry = json.loads(line)
                inp = entry.get("input") if isinstance(entry.get("input"), dict) else {}
                if entry.get("round") == target_round and (
                        "error" in entry or inp.get("status") in ("failed", "cancelled")
                        or entry.get("exit") not in (0, 3)):
                    failed_attempts += 1
    passed = all(r["pass"] for r in reports)
    hashes = {p.name: digest(p.read_bytes()) for p in paths}
    result = dict(passed=passed, hashes=hashes, sha256=plan["sha256"],
                  evidence=plan["evidence"], failed_attempts=failed_attempts)
    seal(base / ("result.json" if second else "round1.json"), result)
    if passed and not second and plan["level"] == "strict":
        print("RECHECK_REQUIRED")
        return 3
    print("PASS" if passed else "BLOCKED")
    return 0 if passed else 1


def initial_reports(folder, plan):
    first = checked(folder / "round1.json")
    if plan["level"] != "strict" or not first["passed"] or len(plan["seats"]) != 3:
        raise ValueError("Strict 1차 통과 필요")
    check_files(folder, first["hashes"])
    reports = [checked(report_path(folder, i)) for i in range(3)]
    validate_sessions(reports)
    seats = {s["index"]: s for s in plan["seats"]}
    if not all(r["pass"] and providers.validate_review_text(r["text"], plan["sha256"], seats[i]["nonce"])
               for i, r in enumerate(reports)):
        raise ValueError("초기 판정 불일치")
    return reports


def t3_recheck_prepare(args):
    folder = args.run_dir.resolve()
    plan, data = verify(folder)
    if plan.get("backend") != "t3":
        raise ValueError("T3 실행 필요")
    reports = initial_reports(folder, plan)
    summary = args.summary.resolve(strict=True)
    raw = summary.read_bytes()
    notes = providers.normalize_packet(raw)
    if not notes.decode().strip():
        raise ValueError("빈 취합본")
    combined = assemble(data, reports, notes)
    seats = [dict(seat, nonce=uuid.uuid4().hex) for seat in plan["seats"][1:]]
    if (folder / "round2-plan.json").exists() or (folder / "round2-packet.txt").exists():
        raise ValueError("이미 재검토된 후보입니다.")
    (folder / "round2").mkdir()
    (folder / "round2-summary.txt").write_bytes(notes)
    second = dict(plan, seats=seats, sha256=digest(combined), original=plan["sha256"],
                  summary=str(summary), summary_file="round2-summary.txt",
                  summary_sha256=digest(raw), summary_norm_sha256=digest(notes))
    return publish(folder, second, combined, True)


def current_plan(folder, second):
    plan, data = verify(folder)
    if plan.get("backend") != "t3":
        raise ValueError("T3 실행 필요")
    if second:
        reports = initial_reports(folder, plan)
        plan = checked(folder / "round2-plan.json")
        snap = folder / plan.get("summary_file", "round2-summary.txt")
        if snap.is_file():
            notes = snap.read_bytes()
            if digest(notes) != plan.get("summary_norm_sha256", digest(notes)):
                raise ValueError("재검토 자료 변경")
            ext = Path(plan["summary"])
            if ext.is_file() and digest(ext.read_bytes()) != plan["summary_sha256"]:
                raise ValueError("재검토 자료 변경")
        else:
            raw = Path(plan["summary"]).read_bytes()
            if digest(raw) != plan["summary_sha256"]:
                raise ValueError("재검토 자료 변경")
            notes = providers.normalize_packet(raw)
        combined = assemble(data, reports, notes)
        if (digest(combined) != plan["sha256"]
                or combined != (folder / "round2-packet.txt").read_bytes()):
            raise ValueError("재검토 자료 변경")
    return plan


def append_record(path, record):
    with path.open("a", encoding="utf8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def acquire_lock(lock, timeout=2.0, stale_after=60.0):
    lock.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    deadline = time.monotonic() + timeout
    while True:
        try:
            with lock.open("x", encoding="utf8") as stream:
                json.dump({"pid": os.getpid(), "token": token, "ts": time.time(),
                           "utc": datetime.now(timezone.utc).isoformat()}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            return token
        except (FileExistsError, PermissionError):
            stale = False
            try:
                info = json.loads(lock.read_text(encoding="utf8"))
                stale = (time.time() - float(info.get("ts", 0))) > stale_after
            except (OSError, ValueError, TypeError):
                try:
                    stale = (time.time() - lock.stat().st_mtime) > stale_after
                except OSError:
                    stale = False
            if stale:
                try:
                    lock.unlink()
                    continue
                except (FileNotFoundError, PermissionError):
                    pass
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"T3 기록 잠금 대기 시간 초과({lock}). 다른 실행이 없다면 잠금 파일을 확인 후 제거하세요.")
            time.sleep(0.05)


def release_lock(lock, token):
    try:
        info = json.loads(lock.read_text(encoding="utf8"))
        if info.get("token") != token:
            return
    except (OSError, ValueError, TypeError):
        return
    try:
        lock.unlink()
    except (FileNotFoundError, PermissionError):
        pass


def reserve_thread(host, child, folder):
    if (not all(isinstance(v, str) and v.strip() and v == v.strip() for v in (host, child))
            or child == host):
        raise ValueError("독립 세션 필요")
    ledger = settings.home() / "t3-threads.jsonl"
    ledger.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if ledger.exists():
        with ledger.open(encoding="utf8") as stream:
            for lineno, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except ValueError as exc:
                    raise ValueError(f"손상된 세션 원장({ledger}:{lineno}): {exc}") from exc
                if item.get("child_thread_id") == child:
                    raise ValueError("중복 세션")
    append_record(ledger, dict(child_thread_id=child, host_thread_id=host, run_dir=str(folder)))


def record_locked(folder, second, index, record):
    plan = current_plan(folder, second)
    seats = {s["index"]: s for s in plan["seats"]}
    if index not in seats or not isinstance(record, dict):
        raise ValueError("Invalid seat or input")
    target = seats[index]["target"]
    nonce = seats[index]["nonce"]
    base = folder / "round2" if second else folder
    path = report_path(base, index)
    result = base / ("result.json" if second else "round1.json")
    if any(p.exists() or p.with_suffix(".sha256").exists() for p in (path, result)):
        raise FileExistsError("이미 기록된 좌석")
    for prior in (folder, folder / "round2"):
        for i in range(3):
            previous = report_path(prior, i)
            if previous.exists() or previous.with_suffix(".sha256").exists():
                report = checked(previous)
                if report["session"] == record.get("child_thread_id"):
                    raise ValueError("중복 세션")
                if report["host_thread_id"] != record.get("host_thread_id"):
                    raise ValueError("호스트 변경")
    reserve_thread(record.get("host_thread_id"), record.get("child_thread_id"), folder)

    def seal_failed(reason):
        seal(path, dict(record, session=record["child_thread_id"], input_hash=plan["sha256"],
                        nonce=nonce, error=reason, **{"pass": False}))

    status = record.get("status")
    if status in ("failed", "cancelled"):
        seal_failed(f"위임 {status}")
        return complete(folder, plan, second, current_failed=True)
    try:
        if status not in ("completed", "success") or record.get("isolation") not in ("worktree", "shared"):
            raise ValueError("위임 실패 또는 격리 정보 누락")
        for field in ("model", "options"):
            observed = record.get("observed_" + field)
            expected = json.dumps(target[field], sort_keys=True)
            if (json.dumps(record.get("requested_" + field), sort_keys=True) != expected
                    or (observed is not None and json.dumps(observed, sort_keys=True) != expected)):
                raise ValueError(f"T3 {field} 불일치")
        git_before, git_after = record.get("git_before"), record.get("git_after")
        if (not isinstance(git_before, str) or not git_before.strip()
                or not isinstance(git_after, str) or not git_after.strip()
                or git_before != git_after):
            raise ValueError("작업 트리 변경 또는 스냅샷 누락")
        passed = providers.validate_review_text(record.get("text"), plan["sha256"], nonce=nonce)
    except ValueError as exc:
        seal_failed(str(exc))
        complete(folder, plan, second, current_failed=True)
        raise
    seal(path, dict(record, session=record["child_thread_id"], input_hash=plan["sha256"],
                    nonce=nonce, **{"pass": passed}))
    return complete(folder, plan, second)


def t3_record(args):
    folder = args.run_dir.resolve(strict=True)
    if not ((folder / "plan.json").is_file() and (folder / ".dev-council-worker").is_file()):
        raise ValueError("유효한 T3 실행 폴더가 아닙니다.")
    second = args.command == "t3-recheck-record"
    attempt = dict(seat=args.seat, round=2 if second else 1, utc=datetime.now(timezone.utc).isoformat())
    try:
        attempt["input"] = stdin_json()
        # Serialize ledger reservation and round completion across host processes.
        lock = settings.home() / "t3-threads.lock"
        token = acquire_lock(lock)
        try:
            attempt["exit"] = record_locked(folder, second, args.seat, attempt["input"])
        finally:
            release_lock(lock, token)
        return attempt["exit"]
    except BaseException as exc:
        attempt["error"] = str(exc)
        raise
    finally:
        try:
            append_record(folder / "attempts.jsonl", attempt)
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    for command in ("detect","self-test","list-presets"):
        subs.add_parser(command)
    for command in ("t3-record", "t3-recheck-record"):
        sub = subs.add_parser(command)
        sub.add_argument("--run-dir", type=Path, required=True)
        sub.add_argument("--seat", type=int, choices=range(1 if "recheck" in command else 0, 3), required=True)
        sub.add_argument("--stdin", action="store_true", required=True)
    for command in ("prepare","run","recheck","t3-prepare","t3-recheck-prepare"):
        sub = subs.add_parser(command)
        sub.add_argument("--timeout", type=int, default=480)
        if command in ("recheck", "t3-recheck-prepare"):
            sub.add_argument("--run-dir",type=Path,required=True)
            sub.add_argument("--summary",type=Path,required=True)
        else:
            if command == "t3-prepare":
                sub.add_argument("--targets-stdin", action="store_true")
            sub.add_argument("--stage",required=True,choices=["reverse-spec","build-verify","evolve-maintain"])
            sub.add_argument("--packet",required=True,type=Path)
            sub.add_argument("--level",choices=list(LEVELS))
            sub.add_argument("--out",type=Path)
    args = parser.parse_args()
    guard()
    if args.command == "t3-prepare":
        return t3_prepare(args)
    if args.command == "t3-recheck-prepare":
        return t3_recheck_prepare(args)
    if args.command in ("t3-record", "t3-recheck-record"):
        return t3_record(args)
    if args.command == "detect":
        print(json.dumps({k:providers.discover(k) for k in ("claude","antigravity","codex")},default=str))
    elif args.command == "list-presets":
        print(json.dumps(LEVELS))
    elif args.command == "self-test":
        import unittest
        tests = Path(__file__).resolve().parents[3] / "tests"
        suite = unittest.defaultTestLoader.discover(str(tests),pattern="test_council.py")
        return int(not unittest.TextTestRunner().run(suite).wasSuccessful())
    elif args.command == "recheck":
        return recheck(args)
    else:
        return round_one(args)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"BLOCKED: {exc}",file=sys.stderr)
        sys.exit(2)
