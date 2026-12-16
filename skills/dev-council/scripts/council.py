"""Run isolated reviews. The calling host owns implementation and integration."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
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


def guard():
    if any(os.environ.get(k) for k in ("DEV_COUNCIL_WORKER", "JK_REVIEW_DELEGATED_BY")):
        raise ValueError("하위 작업에서 재위임할 수 없습니다.")


def ask(member, packet, timeout, role):
    response = providers.review(**member, packet=packet, timeout=timeout, role=role)
    if response["model"] != member["model"] or not response["session"]:
        raise ValueError("실제 실행 모델 또는 세션 확인 실패")
    lines = response["text"].strip().splitlines()
    if "SHA256: " + digest(packet) not in lines:
        raise ValueError("검토 자료 해시 불일치")
    verdicts = [s for s in lines if s.startswith("VERDICT:")]
    if verdicts not in (["VERDICT: PASS"], ["VERDICT: BLOCK"]) or verdicts[0] != lines[-1]:
        raise ValueError("판정 형식 오류")
    if not any(s.strip() and not s.startswith("SHA256:") for s in lines[:-1]):
        raise ValueError("검토 근거 없음")
    return {"model": response["model"], "session": response["session"],
            "text": response["text"], "pass": lines[-1] == "VERDICT: PASS",
            "observed_effort": response.get("observed_effort"), "input_hash": digest(packet)}


def verify(folder):
    plan = json.loads((folder / "plan.json").read_text(encoding="utf8"))
    data = Path(plan["source"]).read_bytes()
    if digest(data) != plan["sha256"] or (folder / "packet.txt").read_bytes() != data:
        raise ValueError("후보 변경. 새 검토가 필요합니다.")
    return plan, data


def check_files(folder, hashes):
    for name, expected in hashes.items():
        if digest((folder / name).read_bytes()) != expected:
            raise ValueError("검토 기록 변경: " + name)


def round_one(args):
    config = settings.load()
    if not config:
        raise ValueError("먼저 settings.py setup으로 사용자 설정을 저장하세요.")
    level = args.level or config["level"]
    if config["level"] == "strict" and args.level not in (None, "strict"):
        raise ValueError("고정 Strict 설정을 변경하려면 setup --replace를 사용하세요.")
    if level == "auto":
        level = "strict" if args.stage != "reverse-spec" else "standard"
    count = LEVELS[level]
    members = config["members"]
    seats = members * count if config["mode"] == "single" else members[:count]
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


def recheck(args):
    folder = args.run_dir.resolve()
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
    combined = data + "\n=== 1차 의견과 취합본 ===\n".encode() + json.dumps(
        [r["text"] for r in initial], ensure_ascii=False).encode() + b"\n" + summary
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


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    for command in ("detect","self-test","list-presets"):
        subs.add_parser(command)
    for command in ("prepare","run","recheck"):
        sub = subs.add_parser(command)
        sub.add_argument("--timeout", type=int, default=480)
        if command == "recheck":
            sub.add_argument("--run-dir",type=Path,required=True)
            sub.add_argument("--summary",type=Path,required=True)
        else:
            sub.add_argument("--stage",required=True,choices=["reverse-spec","build-verify","evolve-maintain"])
            sub.add_argument("--packet",required=True,type=Path)
            sub.add_argument("--level",choices=list(LEVELS))
            sub.add_argument("--out",type=Path)
    args = parser.parse_args()
    guard()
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
