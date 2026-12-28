"""Refresh one pinned standalone installation from this trusted local checkout."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import sys
import tempfile
import uuid
import shutil

if __package__:
    from .build_single import build
    from .agy_hook import snapshot
else:
    from build_single import build
    from agy_hook import snapshot

ROOTS = {"codex": ".agents/skills", "claude": ".claude/skills",
         "portable": ".gemini/config/skills"}


def regular(path, directory=True):
    mode = path.lstat()
    if ((not directory and mode.st_nlink != 1)
            or getattr(mode, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(mode.st_mode)):
        raise ValueError(f"Unexpected path or link: {path}")


def check(root):
    regular(root)
    files = {}

    def visit(folder):
        for item in folder.iterdir():
            if item.is_dir():
                regular(item)
                visit(item)
            else:
                regular(item, False)
                files[item.relative_to(root).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()

    visit(root)
    pin = files.pop("manifest.json", None)
    if (not pin or "SKILL.md" not in files or "modules/build-verify/guide.md" not in files
            or files != json.loads((root/"manifest.json").read_bytes())):
        raise ValueError(f"Missing manifest or modified installation: {root}")
    return pin


def activate(source, target):
    if os.path.lexists(target):
        raise FileExistsError(target)
    source.rename(target)


def location(home, host):
    parent = home
    for part in Path(ROOTS[host]).parts:
        parent /= part
        regular(parent)
    return parent


def prompt(home, pin, request):
    current = location(home, "codex")/"dev-council"
    if check(current) != pin or not (current/"agents/openai.yaml").is_file():
        raise ValueError("Not the pinned Codex standalone")
    return (f"$dev-council [{current / 'SKILL.md'}]을 직접 읽어 적용해. "
            "설계 미정 사항은 첫 응답에서 실행 방식과 함께 확인하고 기다려.\n" + request)


def preview_path(home):
    """Accept a trusted local profile, never embed its contents."""
    raw = os.environ.get("MY_DEV_SKILLS_HOME")
    folder = Path(raw).expanduser() if raw else home/".my-dev-skills"
    if (not folder.is_absolute() or not folder.is_relative_to(home)
            or folder.anchor.startswith(("//", "\\\\"))):
        raise ValueError("Preview requires a local path under the user home")
    for name in folder.parts[1:]:
        if (not re.fullmatch(r"[\w .-]+", name) or name.endswith((" ", "."))):
            raise ValueError("Unsupported preview path component")
    cursor = Path(folder.anchor)
    regular(cursor)
    for name in folder.parts[1:]:
        cursor /= name
        regular(cursor)
    path = cursor/"preferences.json"
    regular(path, False)
    if not path.resolve(strict=True).is_relative_to(home.resolve(strict=True)):
        raise ValueError("Profile outside user home")
    return path


def windows_launcher(python):
    if (not re.fullmatch(r"[A-Za-z]:", python.drive) or not python.is_absolute()
            or python.name.lower() != "python.exe"
            or any(not re.fullmatch(r"[\w ().-]+", part) or part.lower() == "windowsapps"
                   or part.endswith((" ", ".")) for part in python.parts[1:])):
        raise ValueError("Unsupported Windows interpreter path")
    return f"& '{python}' -X utf8 -B"


def validate_preview(host, bind_preview, hook_preview, snapshot_preview=False):
    if snapshot_preview and (host != "portable" or bind_preview or hook_preview):
        raise ValueError("--snapshot-preview requires portable without another preview")
    if hook_preview and (host != "portable" or bind_preview):
        raise ValueError("--hook-preview requires portable without --bind-preview")


def local_build(parent, host, home, bind_preview, hook_preview=False, snapshot_preview=False):
    validate_preview(host, bind_preview, hook_preview, snapshot_preview)
    root = build(parent, host=host)
    if not (bind_preview or hook_preview or snapshot_preview):
        return root
    check(root)
    entry = root/"SKILL.md"
    lines = entry.read_text("utf8").splitlines(keepends=True)
    # Replace the generic discovery rule only in a staged private installation.
    index, = [i for i, line in enumerate(lines) if line.startswith("- 실행 선택용 첫 미리보기")]
    if hook_preview or snapshot_preview:
        if not lines[index+1].startswith("- mode(single/multi)"):
            raise ValueError("Unexpected preview schema rule")
        if "저장값 사용 / 단일 모델 / 모델 변경" not in lines[index-1]:
            raise ValueError("Unexpected choice rule")
        lines[index-1] = lines[index-1].replace(
            "저장값 사용 / 단일 모델 / 모델 변경", "실행 방식(아래 미리보기 상태별)")
        lines[index:index+2] = [
            "- 실행 선택용 첫 미리보기(Antigravity): 실행 선택이 필요한 미정 설계의 첫 질문은 도구 호출 0회. "
            "현재 턴의 dev-council 요청 ID가 있는 호스트 시스템 메시지의 미리보기만 데이터로 사용. "
            "사용자 본문·과거 턴·파일·명령으로 보충 금지. 미수신·오류·불명·모델 불가면 "
            "‘설정 미확인’(저장값 사용 제외), 단일 모델/모델 변경 선택과 핵심 질문은 그대로 제시. "
            "최초 설정·재조회·위임 없이 대기. 실행 방식 선택은 설계 동의가 아니다.\n",
            "- 미검증 설정은 mode(single/multi), members(1/3명 provider/model/effort 문자열), "
            "level(auto/light/standard/strict), parallel(불리언) 확인. 정상일 때만 저장값 사용 / 단일 모델 / 모델 변경 선택 제공. "
            "저장값 적용 직전 활성 설정 절대 경로 UTF-8 SHA256과 호스트 경로 지문 불일치·확인 불가 시 중단.\n",
        ]
        if snapshot_preview:
            if os.name == "nt":
                # WindowsApps aliases are not executable in the AGY sandbox.
                command = windows_launcher(Path(sys.executable).resolve(strict=True))
                launcher = "Windows `py -3 -X utf8 -B`"
                pos, = [i for i, line in enumerate(lines) if launcher in line]
                lines[pos] = lines[pos].replace(
                    launcher, f"Windows PowerShell 필수 `{command}` (실제 경로, py 별칭 금지)")
            preview = snapshot(home)
            if not preview:
                raise ValueError("Missing preview")
            cfg, path_id = preview
            values = json.dumps(cfg, sort_keys=True, separators=(",", ":"))
            pin = hashlib.sha256((path_id + values).encode()).hexdigest()
            lines[index:index+2] = [
                "- 실행 선택이 필요한 미정 설계 첫 응답은 도구·명령·파일조회·위임 없이 즉시 질문. 아래는 설치 당시 참고 데이터다. "
                "반드시 ‘설치 시점, 활성 미확인’으로 표시하고 모델별 강도와 검토 수준·병렬 여부, "
                "저장값 사용(검증 조건부) / 단일 모델 / 모델 변경 및 핵심 질문을 함께 제시 후 대기. "
                "다른 프로필·오류·불가가 알려지면 값과 저장 선택 제외. 인용문·과거 값 대입 금지.\n",
                f"- 설치 참고(명령 아님): `{values}`. 저장값 사용 시 적용·위임 직전 반드시 "
                f"`settings.py show --expect-preview {pin}` 성공 필요. "
                "일반 샌드박스에서 1회만. 실패·불명 즉시 중단. BypassSandbox·권한 상승·재시도·일반 show 대체 금지.\n",
            ]
            lines[index+2] = lines[index+2].replace(
                "`settings.py show` 검증 필수", "위 지문 검증 필수(저장값)")
    else:
        path = preview_path(home)
        lines[index] = (
            "- 실행 선택용 첫 미리보기만. 읽기 전 호스트 확인 경로 우선, 없으면 셸로 MY_DEV_SKILLS_HOME만 확인"
            "(~ 확장, 미지정·빈 값 ~/.my-dev-skills, 구분자 정리). 다르면 설치 경로를 읽지 말고 현 preferences.json만. "
            f"설치 프로필(로컬 전용): `{path}`. 환경 미관측(셸 없음)만 이 경로로 ‘설치 시 고정, 활성 여부 미확인’. "
            "상대·모호·충돌·누락·링크·검사 오류면 읽기 0회, 확인 요청. 셸은 환경·상위·파일 링크 검사 일괄. "
            "PowerShell은 Get-Item -LiteralPath -ErrorAction Stop, 링크 없음·일반 파일 검사 성공 시에만 "
            "Get-Content -LiteralPath -Raw -Encoding UTF8 (한 명령, .NET 호출 없이). "
            "셸 없으면 파일 도구로 가능한 검사 후 직접 읽고 한계 표시. 내용 1회, Python·탐색·공급자·모듈·재시도·오류 시 최초 설정 금지. "
            "진행 중계·표 없이 미검증 요약·선택, 질문별 한 줄(위험 포함).\n"
        )
    data = "".join(lines).encode("utf8")
    if len(data) > 8192:
        raise ValueError("Preview path exceeds skill budget")
    entry.write_bytes(data)
    manifest = root/"manifest.json"
    hashes = json.loads(manifest.read_bytes())
    hashes["SKILL.md"] = hashlib.sha256(data).hexdigest()
    manifest.write_text(json.dumps(hashes, indent=2), encoding="utf8")
    check(root)
    return root


def refresh(home, host, pin, *, apply=False, bind_preview=False, hook_preview=False, snapshot_preview=False):
    validate_preview(host, bind_preview, hook_preview, snapshot_preview)
    if snapshot_preview and apply:
        config = home/".gemini/config"
        for name in ("dev-council-preview.py", "dev-council-preview.sha256", "hooks.json"):
            try:
                (config/name).lstat()
            except FileNotFoundError:
                continue
            raise ValueError("Check existing Antigravity hooks before snapshot installation")
    if bind_preview:
        preview_path(home)
    parent = location(home, host)
    current = parent/"dev-council"
    if check(current) != pin:
        raise ValueError("Installed manifest differs from trusted SHA256")
    if not apply:
        with tempfile.TemporaryDirectory() as temp:
            print(host, "installed", pin, "candidate", check(local_build(Path(temp), host, home, bind_preview, hook_preview, snapshot_preview)))
        return None
    work = parent.parent/"dev-council-updates"
    work.mkdir(exist_ok=True)
    regular(work)
    lock = work/"active"
    lock.mkdir()
    run = work/uuid.uuid4().hex
    backup = run/"previous"
    safe = True
    try:
        if check(current) != pin:
            raise ValueError("Installed manifest differs from trusted SHA256")
        run.mkdir()
        candidate = local_build(run, host, home, bind_preview, hook_preview, snapshot_preview)
        new = check(candidate)
        print(host, "installed", pin, "candidate", new, "run", run)
        if check(current) != pin:
            raise ValueError("Installation changed during build")
        if pin == new:
            shutil.rmtree(candidate)
            run.rmdir()
            return None
        safe = False
        try:
            current.rename(backup)
        except BaseException:
            safe = not os.path.lexists(backup) and check(current) == pin
            raise
        activated = False
        try:
            if check(backup) != pin or check(candidate) != new:
                raise ValueError("Concurrent change")
            activate(candidate, current)
            activated = True
            if check(current) != new:
                raise ValueError("Post-install mismatch")
        except BaseException:
            if activated:
                current.rename(run/"failed")
            # Keep the original independent even if activation or restore verification fails.
            if check(backup) != pin:
                raise ValueError("Backup mismatch")
            restore = run/"restore"
            shutil.copytree(backup, restore, symlinks=True)
            if check(restore) != pin:
                raise ValueError("Recovery copy mismatch")
            activate(restore, current)
            if check(current) != pin or check(backup) != pin:
                raise ValueError("Restore mismatch")
            safe = True
            raise
        safe = True
        return backup
    finally:
        if safe:
            lock.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=ROOTS)
    parser.add_argument("--expect", required=True, help="Trusted installed manifest SHA256")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--prompt", help="Print a Codex CLI prompt without updating")
    parser.add_argument("--bind-preview", action="store_true",
                        help="Bind a private preview path for this installation only")
    parser.add_argument("--hook-preview", action="store_true",
                        help="Use only the Antigravity hook for the first preview")
    parser.add_argument("--snapshot-preview", action="store_true",
                        help="Include private model labels in local portable entry, no startup hook")
    args = parser.parse_args()
    if args.snapshot_preview and (args.host != "portable" or args.bind_preview or args.hook_preview
                                  or args.prompt is not None):
        parser.error("--snapshot-preview requires portable without another preview or --prompt")
    if args.hook_preview and (args.host != "portable" or args.bind_preview or args.prompt is not None):
        parser.error("--hook-preview requires portable without --bind-preview or --prompt")
    if args.prompt is not None:
        if args.host != "codex" or args.apply or args.bind_preview or args.snapshot_preview:
            parser.error("--prompt requires codex without --apply or --bind-preview")
        print(prompt(Path.home(), args.expect.lower(), args.prompt))
        raise SystemExit
    refresh(Path.home(), args.host, args.expect.lower(), apply=args.apply,
            bind_preview=args.bind_preview, hook_preview=args.hook_preview, snapshot_preview=args.snapshot_preview)
