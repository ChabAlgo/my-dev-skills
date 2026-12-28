"""Build a self-contained skill in a NEW directory, without modifying user settings."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import posixpath
import re

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from install import SKILLS


def resolve_references(payload):
    # Resolve sibling references relative to each generated document, not the caller's cwd.
    targets = {name: ("SKILL.md" if name == "dev-council" else f"modules/{name}/guide.md")
               for name in SKILLS}
    sibling = re.compile(r"(?<![\w./-])skills/(" + "|".join(map(re.escape, SKILLS)) + r")(?![a-zA-Z0-9_-])(?:/([a-zA-Z0-9_./-]+))?")
    for rel, data in payload.items():
        if rel.endswith(".md"):
            def local(match):
                target = targets[match[1]]
                suffix = match[2]
                if suffix and suffix != "SKILL.md":
                    target = posixpath.join(posixpath.dirname(target), suffix)
                if target not in payload:
                    raise ValueError(f"Missing module: {target}")
                return posixpath.relpath(target, posixpath.dirname(rel) or ".")
            payload[rel] = sibling.sub(local, data.decode("utf8")).encode("utf8")


HOSTS = ("portable", "claude", "codex")


def build(parent, *, host="portable"):
    if host not in HOSTS:
        raise ValueError("Unsupported skill host")
    output = parent.resolve() / "dev-council"
    if output.is_relative_to(ROOT / "skills"):
        raise ValueError("Choose a destination outside the source skills")
    files = {"VERSION": ROOT / "VERSION", "LICENSE": ROOT / "LICENSE",
             "tests/test_council.py": ROOT / "tests/test_council.py"}
    for name in SKILLS:
        source = ROOT / "skills" / name
        main = name == "dev-council"
        prefix = "" if main else f"modules/{name}/"
        files[prefix + ("SKILL.md" if main else "guide.md")] = source / "SKILL.md"
        for directory in ("assets", "references"):
            for path in (source / directory).glob("*.md"):
                files[prefix + directory + "/" + path.name] = path
    for script in ("council", "council_runtime", "plan_check", "decisions", "providers", "settings"):
        files[f"scripts/{script}.py"] = ROOT / "skills/dev-council/scripts" / (script + ".py")
    payload = {}
    for rel, path in files.items():
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"Unexpected file: {path}")
        payload[rel] = path.read_bytes()
    resolve_references(payload)
    if host == "codex":
        payload["agents/openai.yaml"] = b"policy:\n  allow_implicit_invocation: false\n"
    elif host == "claude":
        lines = payload["SKILL.md"].splitlines(keepends=True)
        if not lines or lines[0].strip() != b"---":
            raise ValueError("Missing skill frontmatter")
        lines.insert(1, b"disable-model-invocation: true\n")
        payload["SKILL.md"] = b"".join(lines)
    # The source fixture locates scripts relative to the full seven-skill repository.
    payload["tests/test_council.py"] = payload["tests/test_council.py"].replace(
        b"'skills/dev-council/scripts'", b"'scripts'")
    output.mkdir(parents=True, exist_ok=False)
    for rel, data in payload.items():
        target = output / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    hashes = {rel: hashlib.sha256(data).hexdigest() for rel, data in payload.items()}
    (output / "manifest.json").write_text(json.dumps(hashes, indent=2), encoding="utf8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--host", choices=HOSTS, default="portable")
    args = parser.parse_args()
    print(build(args.destination, host=args.host))
