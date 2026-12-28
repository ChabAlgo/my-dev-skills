"""Offline change classification and explicit local verification."""
from datetime import datetime, timezone
from hashlib import sha256, file_digest
import json
import os
from pathlib import Path
import re
import subprocess
import time
import uuid


def utc():
    return datetime.now(timezone.utc).isoformat()


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


RISK = {
    "decision": r"threshold|verdict|판정|임계값|\bplc\b|interlock|safety|score\s*[<>]",
    "security": r"auth(?!ors?\b)|password|secret|token|credential|permission|security|crypto|session|oauth|login|access[_-]?control|인증|권한|암호",
    "storage": r"migrat|database|schema|\.sql\b|drop\s+|truncate\s+|delete\s+from|데이터베이스",
    "delivery": r"cmakelists\.txt\b|\.github/|deploy|release|publish|install|docker|terraform|\.lock\b|package(-lock)?\.json|requirements|pyproject|pom\.xml|ci/",
    "execution": r"subprocess|shell\s*=|os\.system|eval\(|exec\(|rmtree|unlink\(|rm\s+-|chmod|sudo",
    "contract": r"\bapi\b|breaking|payment|billing|public[_-]?interface|결제",
    "structural": r"binary files|git binary patch|deleted file mode|rename from|old mode|new mode|160000|120000",
}


def spacing_hint(text, paths):
    """Only relax a single, fully framed replacement. Keep independent risk signals."""
    if len(paths) != 1 or Path(next(iter(paths))).suffix.lower() != ".css":
        return None
    name, = paths
    path = re.escape(name)
    match = re.fullmatch(
        rf"(?:diff --git a/{path} b/{path}\n(?:index [0-9a-f]+\.\.[0-9a-f]+ 100644\n)?)?"
        rf"--- a/{path}\n\+\+\+ b/{path}\n@@ -(\d+(?:,\d+)?) \+\1 @@[^\n]*\n"
        r"(?: [^\n]*\n)*-([^\n]+)\n\+([^\n]+)(?:\n [^\n]*)*\n?", text.replace("\r\n", "\n"))
    if not match:
        return None
    before, after = match.group(2, 3)
    padding = r"([ \t]*padding:[ \t]*)([1-9][0-9]?)px;"
    left, right = (re.fullmatch(padding, line) for line in (before, after))
    if left and right and left[1] == right[1] and 0 < abs(int(left[2]) - int(right[2])) <= 4:
        return "spacing"
    return None


def triage(path):
    source = path.resolve(strict=True)
    raw = source.read_bytes()
    text = raw.decode("utf-8-sig")
    if not text.strip():
        raise ValueError("Empty diff")
    paths = set()
    changes = 0
    reasons, edits, metadata = [], [], []
    old = new = 0
    code_edits = []
    pair = set()
    for line in text.split("\n"):
        line = line.removesuffix("\r")
        if line.startswith("\\ No newline at end of file"):
            continue
        if old or new:
            if line.startswith((" ", "+", "-")):
                old -= int(line[0] != "+")
                new -= int(line[0] != "-")
                if min(old, new) < 0:
                    reasons.append("invalid-hunk")
                    old = new = 0
                if line[0] != " ":
                    edits.append(line[1:])
                    if not pair or any(Path(n).suffix.lower() not in {".md", ".rst"} for n in pair):
                        code_edits.append(line[1:])
                    changes += 1
                continue
            reasons.append("invalid-hunk")
            old = new = 0
        if line.startswith("@@"):
            match = re.match(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", line)
            if match:
                old, new = map(int, match.groups("1"))
            else:
                reasons.append("invalid-hunk")
        elif line.startswith(("+++ ", "--- ")):
            if line.startswith("--- "):
                pair.clear()
            name = line[4:].split("\t")[0]
            if name != "/dev/null":
                pair.add(name)
                paths.add(re.sub(r"^[ab]/", "", name))
        elif line.startswith(("+", "-")):
            edits.append(line[1:])
            changes += 1
            reasons.append("unframed-edit")
        elif line.startswith("diff --git "):
            pair.clear()
            match = re.fullmatch(r"diff --git a/(.+) b/(.+)", line)
            if match:
                paths.update(match.groups())
            else:
                reasons.append("unknown-path")
        elif not line.startswith(" "):
            metadata.append(line)
    if old or new:
        reasons.append("invalid-hunk")
    signal = "\n".join([*paths, *edits, *metadata])
    hint = spacing_hint(text, paths) if not reasons else None
    reasons.extend(key for key, regex in RISK.items() if re.search(regex, signal, re.I))
    if any(Path(name).name.lower() in {"guide.md", "skill.md", "agents.md", "claude.md", "gemini.md"}
           or "/references/" in "/" + name.lower() for name in paths):
        reasons.append("instructions")
    # Preprocessor branches need separate handling (#ifdef is a single token).
    directive = r"^\s*#\s*(?:if|elif|ifdef|ifndef|elifdef|elifndef|else|endif|define|undef)\b"
    decision = r"[<>]=?|[!=]=|&&|\|\||\b(?:limit|cutoff|allow|deny|return|raise|if|elif|while|and|or|unless)\b|=\s*-?\d"
    if any(re.search(decision, line, re.I) or re.match(directive, line, re.I) for line in code_edits):
        reasons.append("decision")
    if not paths or not changes or "\0" in text:
        reasons.append("unknown-change")
    if changes >= 300 or len(paths) >= 10:
        reasons.append("large")
    docs = all(Path(name).suffix.lower() in {".md", ".rst", ".txt"} for name in paths)
    light = (docs and changes <= 50) or hint == "spacing"
    level = "strict" if reasons else "light" if light else "standard"
    return dict(source=str(source), sha256=sha256(raw).hexdigest(), level=level,
                reasons=sorted(set(reasons)) or [hint or ("documentation" if level == "light" else "ordinary")],
                files=len(paths), changed_lines=changes)


def fingerprint(cwd, diff, evidence=None):
    if diff:
        return dict(kind="diff", sha256=checksum(diff))
    # Include untracked contents. Never invoke external diff or textconv drivers.
    def git(*args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, shell=False,
                              capture_output=True, timeout=30).stdout

    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").rstrip(b"\r\n")))
    cwd = root
    state = sha256(git("rev-parse", "--verify", "HEAD"))
    state.update(git("diff", "--no-ext-diff", "--no-textconv", "--binary", "HEAD", "--"))
    state.update(git("diff", "--cached", "--no-ext-diff", "--no-textconv", "--binary", "HEAD", "--"))
    for item in sorted(git("ls-files", "--others", "--exclude-standard", "--full-name", "-z").split(b"\0")):
        if item:
            path = root / os.fsdecode(item)
            if evidence and path.is_relative_to(evidence):
                continue
            if path.is_symlink():
                value = "link:" + os.readlink(path)
            elif path.is_file():
                value = checksum(path)
            else:
                raise ValueError("Unsupported untracked file")
            state.update(item + b"\0" + os.fsencode(value) + b"\0")
    return dict(kind="git", sha256=state.hexdigest())


def snapshot(cwd, diff, evidence):
    try:
        return fingerprint(cwd, diff, evidence)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return dict(kind="unknown", sha256=None, error=type(exc).__name__)


def criteria_digest(criteria, requirements):
    rules = {key: criteria[key] for key in requirements}
    return sha256(json.dumps(rules, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verify_run(args, root, seal):
    if len(args.argv) < 2 or args.argv[0] != "--" or not args.argv[1].strip() or args.timeout <= 0:
        raise ValueError("Expected positive timeout and -- PROGRAM [ARG ...]")
    argv = args.argv[1:]
    cwd = args.cwd.resolve(strict=True)
    if not cwd.is_dir():
        raise ValueError("Expected directory")
    diff = args.diff.resolve(strict=True) if args.diff else None
    folder = root.resolve() / uuid.uuid4().hex
    folder.mkdir(mode=0o700, parents=True)
    start = dict(argv=argv, cwd=str(cwd), timeout=args.timeout, started_utc=utc(),
                 diff=str(diff) if diff else None, before=snapshot(cwd, diff, folder))
    start["requirements"] = getattr(args, "requirement", [])
    if getattr(args, "plan", None):
        criteria = json.loads(args.plan.read_text(encoding="utf-8-sig"))["criteria"]
        start["criteria_sha256"] = criteria_digest(criteria, start["requirements"])
    seal(folder / "start.json", start)
    result = dict(start, exit_code=None, usage=None, usage_status="unknown")
    stdout, stderr = folder / "stdout.bin", folder / "stderr.bin"
    with stdout.open("xb") as out, stderr.open("xb") as err:
        begin = time.monotonic()
        try:
            proc = subprocess.run(argv, cwd=cwd, timeout=args.timeout, shell=False,
                                  stdin=subprocess.DEVNULL, stdout=out, stderr=err)
            result.update(exit_code=proc.returncode, status="passed" if proc.returncode == 0 else "failed")
        except subprocess.TimeoutExpired:
            result.update(status="timeout")
        except KeyboardInterrupt:
            result.update(status="interrupted")
        except (OSError, ValueError) as exc:
            result.update(status="error", error=str(exc))
        result.update(duration_seconds=time.monotonic() - begin, ended_utc=utc())
    after = snapshot(cwd, diff, folder)
    known = bool(start["before"]["sha256"] and after["sha256"])
    result.update(after=after, changed=(start["before"] != after) if known else None,
                  hashes={p.name: checksum(p) for p in (stdout, stderr, folder / "start.json")})
    seal(folder / "verification.json", result)
    print(json.dumps(dict(result, run_dir=str(folder))))
    return {"passed": 0, "failed": 1, "interrupted": 130}.get(result["status"], 2)


def current_evidence(folder, expected_cwd, requirements=(), criteria=None, *, observe=None):
    """Only local change detection. Do not execute commands from submitted records."""
    def load(name):
        path = folder / name
        if checksum(path) != json.loads(path.with_suffix(".sha256").read_bytes()):
            raise ValueError("Record changed")
        return json.loads(path.read_bytes())

    try:
        start, run = load("start.json"), load("verification.json")
        if any(run[k] != value for k, value in start.items()):
            return "inconsistent"
        if run["status"] != "passed" or run["exit_code"] != 0:
            return "failed"
        if not set(requirements) <= set(start.get("requirements", [])):
            return "unbound"
        if criteria is not None and start.get("criteria_sha256") != criteria_digest(criteria, start["requirements"]):
            return "criteria-changed"
        for name in ("start.json", "stdout.bin", "stderr.bin"):
            if checksum(folder / name) != run["hashes"][name]:
                return "modified"
        if (not expected_cwd or Path(start["cwd"]).resolve() != expected_cwd.resolve()
                or start["before"]["kind"] != "git"):
            return "unknown"
        if start["before"] != run["after"]:
            return "stale"
        current = observe(folder) if observe else snapshot(expected_cwd, None, folder)
        if run["after"] != current:
            return "stale"
        # Fail closed on unrecognised runners. A process exit alone is not a test count.
        with (folder / "stderr.bin").open("rb") as stream:
            stream.seek(max(0, stream.seek(0, 2) - 16384))
            report = stream.read().decode("utf8", "replace").strip()
        match = re.search(r"(?m)^Ran (\d+) tests? in [^\r\n]+\s+OK(?: \(skipped=(\d+)\))?\Z", report)
        if not match or not any(start["argv"][i:i+2] == ["-m", "unittest"]
                                for i in range(1, len(start["argv"]))):
            return "manual-check"
        count, skipped = map(int, match.groups("0"))
        if count <= skipped:
            return "empty"
        return "partial" if skipped else "current"
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError):
        return "unknown"


def inspect_project(root, limit=1500):
    """Bounded, offline hints only. Never follow junctions or run project code."""
    import stat
    groups = {
        "python": {"pyproject.toml", "requirements.txt", ".py"},
        "web": {"package.json", ".tsx", ".vue", ".html", ".css"},
        "desktop": {".sln", ".csproj", ".xaml", ".ui"},
        "data": {".sql", "schema.prisma", "migrations"},
        "device": {".halcon", ".hdev", ".vpp", "plc", "camera"},
        "tests": {"test", "tests", "__tests__", "pytest.ini"},
        "delivery": {"dockerfile", ".github", "install.py"},
        "rules": {"agents.md", "readme.md", "claude.md"},
    }
    skip = {".git", "node_modules", ".venv", "__pycache__", "bin", "obj", "dist", "build"}
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected project folder")
    hints, pending, count, errors = {}, [root], 0, 0
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    if count >= limit:
                        return dict(signals=hints, truncated=True, errors=errors)
                    count += 1
                    name = entry.name.lower()
                    if name in skip or entry.is_symlink():
                        continue
                    if os.name == "nt" and entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        continue
                    path = Path(entry.path)
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(path)
                    for group, markers in groups.items():
                        if name in markers or path.suffix.lower() in markers:
                            hints.setdefault(group, str(path.relative_to(root)))
        except OSError:
            errors += 1
    return dict(signals=hints, truncated=False, errors=errors)
