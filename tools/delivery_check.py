"""Offline delivery integrity checker for My Dev Skills (Python 3.11+ stdlib).

Compares `git ls-files` against actual required files on disk and audits
release ZIP packages for missing files, content drift, broken internal links,
forbidden/secret artifacts, path traversal, version drift, and SHA-256 checksums.

Local verification only: never deploys, tags, pushes, or modifies installed skills.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from typing import Any
import zipfile

SKILLS = (
    "dev-council",
    "reverse-spec",
    "build-verify",
    "evolve-maintain",
    "independent-review",
    "project-memory",
    "self-improvement",
)

CORE_ROOT_FILES = (
    ".gitignore",
    "AGENTS.md",
    "CHANGELOG.md",
    "CLAUDE.md",
    "LICENSE",
    "README.md",
    "VERSION",
    "agents.config.json",
    "install.ps1",
    "install.py",
    "install.sh",
)

CORE_SCRIPT_FILES = (
    "skills/dev-council/scripts/council.py",
    "skills/dev-council/scripts/providers.py",
    "skills/dev-council/scripts/settings.py",
)

CORE_TEST_FILES = (
    "tests/test_council.py",
    "tests/test_install.py",
    "tests/test_providers.py",
    "tests/test_settings.py",
    "tests/test_skills.py",
)

FORBIDDEN_DIR_NAMES = frozenset(
    {
        ".git",
        "__pycache__",
        ".council_runs",
        ".my-dev-skills",
        ".ai",
        ".venv",
        ".pytest_cache",
    }
)
FORBIDDEN_FILE_NAMES = frozenset(
    {
        ".DS_Store",
        "Thumbs.db",
        ".env",
        "preferences.json",
        "providers.json",
        "models-cache.json",
    }
)
FORBIDDEN_SUFFIXES = frozenset({".pyc", ".pyo", ".pyd", ".tmp"})

LINK_RE = re.compile(r"\]\(([^)#]*)(?:#[^)]*)?\)")
SHA256_LINE_RE = re.compile(r"^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$")
FIXED_ZIP_DATE = (2026, 1, 1, 0, 0, 0)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def normalize_rel_path(raw: str) -> str:
    path = raw.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path.rstrip("/")


def is_forbidden_path(rel_path: str) -> str | None:
    norm = normalize_rel_path(rel_path)
    parts = PurePosixPath(norm).parts
    if not parts:
        return "empty path"
    for part in parts[:-1]:
        if part in FORBIDDEN_DIR_NAMES:
            return f"forbidden directory component '{part}'"
    name = parts[-1]
    if name in FORBIDDEN_DIR_NAMES:
        return f"forbidden directory '{name}'"
    if name in FORBIDDEN_FILE_NAMES or name.startswith(".env."):
        return f"forbidden secret or local state file '{name}'"
    suffix = PurePosixPath(name).suffix.lower()
    if suffix in FORBIDDEN_SUFFIXES:
        return f"forbidden temporary or compiled suffix '{suffix}'"
    if len(parts) >= 3 and parts[0] == "skills" and parts[2] == "resources":
        return "legacy 'resources/' directory is forbidden since v1.2.0"
    return None


def _local_links(text: str) -> list[str]:
    return [t for t in LINK_RE.findall(text) if t and "://" not in t]


def _resolve_posix_relative(doc_rel: str, target: str) -> str | None:
    if target.startswith(("/", "\\")):
        return None
    base_parts = list(PurePosixPath(doc_rel).parent.parts)
    if base_parts == ["."]:
        base_parts = []
    for part in PurePosixPath(target.replace("\\", "/")).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not base_parts:
                return None
            base_parts.pop()
        else:
            base_parts.append(part)
    return "/".join(base_parts)


def _check_version_texts(version_text: str, readme_text: str, changelog_text: str) -> list[str]:
    errors: list[str] = []
    version = version_text.strip()
    if not version:
        return ["VERSION file is empty"]
    if f"version-{version}-blue" not in readme_text:
        errors.append(f"README.md badge does not match VERSION {version}")
    match = re.search(r"^## v(\S+)", changelog_text, re.M)
    if not match or match.group(1) != version:
        top = match.group(1) if match else "<missing>"
        errors.append(f"CHANGELOG.md top heading v{top} does not match VERSION {version}")
    branch_tags = set(re.findall(r"--branch v(\S+) ", readme_text))
    if branch_tags and branch_tags != {version}:
        errors.append(f"README.md --branch tags {sorted(branch_tags)} do not match VERSION {version}")
    detach_tags = set(re.findall(r"--detach v(\S+)", readme_text))
    if detach_tags and detach_tags != {version}:
        errors.append(f"README.md --detach tags {sorted(detach_tags)} do not match VERSION {version}")
    return errors


def static_required_files() -> list[str]:
    files = list(CORE_ROOT_FILES)
    files.extend(f"skills/{name}/SKILL.md" for name in SKILLS)
    files.extend(CORE_SCRIPT_FILES)
    files.extend(CORE_TEST_FILES)
    return sorted(set(files))


def collect_required_files(
    repo_root: Path,
    *,
    include_optional_existing: bool = True,
) -> dict[str, Any]:
    root = repo_root.resolve()
    static_req = set(static_required_files())
    dynamic_req = set(static_req)
    missing_on_disk: set[str] = set()
    broken_links: list[dict[str, str]] = []
    empty_resource_dirs: list[str] = []
    forbidden_on_disk: list[dict[str, str]] = []

    for rel in sorted(static_req):
        if not (root / rel).is_file():
            missing_on_disk.add(rel)

    # Discover all actual required skill files (references/, assets/, scripts/)
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        for skill in SKILLS:
            skill_dir = skills_dir / skill
            for sub in ("references", "assets"):
                sub_dir = skill_dir / sub
                if not sub_dir.is_dir():
                    empty_resource_dirs.append(f"skills/{skill}/{sub}")
                    continue
                found_file = False
                for p in sorted(sub_dir.rglob("*")):
                    if p.is_file():
                        rel = normalize_rel_path(str(p.relative_to(root)))
                        reason = is_forbidden_path(rel)
                        if reason:
                            forbidden_on_disk.append({"path": rel, "reason": reason})
                        else:
                            dynamic_req.add(rel)
                            found_file = True
                if not found_file:
                    empty_resource_dirs.append(f"skills/{skill}/{sub}")

            scripts_dir = skill_dir / "scripts"
            if scripts_dir.is_dir():
                for p in sorted(scripts_dir.rglob("*")):
                    if p.is_file():
                        rel = normalize_rel_path(str(p.relative_to(root)))
                        reason = is_forbidden_path(rel)
                        if reason:
                            forbidden_on_disk.append({"path": rel, "reason": reason})
                        else:
                            dynamic_req.add(rel)

            legacy_res = skill_dir / "resources"
            if legacy_res.exists():
                forbidden_on_disk.append(
                    {"path": f"skills/{skill}/resources", "reason": "legacy 'resources/' directory is forbidden since v1.2.0"}
                )

    # Discover all test_*.py files under tests/
    tests_dir = root / "tests"
    if tests_dir.is_dir():
        for p in sorted(tests_dir.rglob("test_*.py")):
            if p.is_file():
                rel = normalize_rel_path(str(p.relative_to(root)))
                if not is_forbidden_path(rel):
                    dynamic_req.add(rel)

    # Include tools/ and EVALUATION.md if present on disk
    if include_optional_existing:
        eval_md = root / "EVALUATION.md"
        if eval_md.is_file():
            dynamic_req.add("EVALUATION.md")
        tools_dir = root / "tools"
        if tools_dir.is_dir():
            for p in sorted(tools_dir.rglob("*")):
                if p.is_file():
                    rel = normalize_rel_path(str(p.relative_to(root)))
                    reason = is_forbidden_path(rel)
                    if reason:
                        forbidden_on_disk.append({"path": rel, "reason": reason})
                    else:
                        dynamic_req.add(rel)

    # Check markdown local links in README.md and skills/**/*.md
    readme = root / "README.md"
    if readme.is_file():
        for target in _local_links(readme.read_text(encoding="utf-8")):
            resolved = _resolve_posix_relative("README.md", target)
            if not resolved:
                broken_links.append({"doc": "README.md", "target": target, "reason": "escapes repository root"})
            elif not (root / resolved).exists():
                broken_links.append({"doc": "README.md", "target": target, "reason": "target does not exist"})
            elif (root / resolved).is_file():
                dynamic_req.add(resolved)

    for skill in SKILLS:
        skill_dir = root / "skills" / skill
        if not skill_dir.is_dir():
            continue
        for doc in sorted(skill_dir.rglob("*.md")):
            doc_rel = normalize_rel_path(str(doc.relative_to(root)))
            for target in _local_links(doc.read_text(encoding="utf-8")):
                resolved = _resolve_posix_relative(doc_rel, target)
                if not resolved:
                    broken_links.append({"doc": doc_rel, "target": target, "reason": "escapes repository root"})
                    continue
                if not resolved.startswith(f"skills/{skill}/"):
                    broken_links.append({"doc": doc_rel, "target": target, "reason": "link leaves skill folder"})
                    continue
                if not (root / resolved).is_file():
                    broken_links.append({"doc": doc_rel, "target": target, "reason": "target file missing"})
                    missing_on_disk.add(resolved)
                else:
                    dynamic_req.add(resolved)

    # Check forbidden files sitting at repo root (excluding .git directory itself)
    for item in sorted(root.iterdir()):
        if item.name == ".git":
            continue
        rel = normalize_rel_path(item.name)
        reason = is_forbidden_path(rel)
        if reason:
            forbidden_on_disk.append({"path": rel, "reason": reason})

    version_errors: list[str] = []
    if all((root / f).is_file() for f in ("VERSION", "README.md", "CHANGELOG.md")):
        version_errors = _check_version_texts(
            (root / "VERSION").read_text(encoding="utf-8"),
            (root / "README.md").read_text(encoding="utf-8"),
            (root / "CHANGELOG.md").read_text(encoding="utf-8"),
        )

    ok = not (missing_on_disk or broken_links or empty_resource_dirs or forbidden_on_disk or version_errors)
    return {
        "ok": ok,
        "repo_root": str(root),
        "static_required": sorted(static_req),
        "required_files": sorted(dynamic_req),
        "missing_on_disk": sorted(missing_on_disk),
        "broken_links": broken_links,
        "empty_resource_dirs": sorted(empty_resource_dirs),
        "forbidden_on_disk": forbidden_on_disk,
        "version_errors": version_errors,
    }


def git_ls_files(repo_root: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip() or "git ls-files failed"
        raise ValueError(f"Cannot read git tracked files in {repo_root}: {detail}")
    raw = proc.stdout.decode("utf-8")
    paths = [normalize_rel_path(entry) for entry in raw.split("\0") if entry]
    return sorted(set(paths))


def check_git(
    repo_root: Path,
    *,
    tracked_files: list[str] | None = None,
    include_optional_existing: bool = True,
) -> dict[str, Any]:
    root = repo_root.resolve()
    disk = collect_required_files(root, include_optional_existing=include_optional_existing)
    tracked = sorted({normalize_rel_path(p) for p in tracked_files}) if tracked_files is not None else git_ls_files(root)

    tracked_set = set(tracked)
    required_set = set(disk["required_files"])

    untracked_required = sorted(p for p in (required_set - tracked_set) if (root / p).is_file())
    deleted_but_tracked = sorted(p for p in tracked_set if not (root / p).is_file())
    forbidden_tracked = [
        {"path": p, "reason": reason}
        for p in tracked
        if (reason := is_forbidden_path(p)) is not None
    ]
    extra_tracked = sorted(tracked_set - required_set)

    ok = not (
        disk["missing_on_disk"]
        or disk["broken_links"]
        or disk["empty_resource_dirs"]
        or disk["version_errors"]
        or untracked_required
        or deleted_but_tracked
        or forbidden_tracked
    )
    return {
        "ok": ok,
        "repo_root": str(root),
        "tracked_count": len(tracked),
        "required_count": len(required_set),
        "missing_on_disk": disk["missing_on_disk"],
        "untracked_required": untracked_required,
        "deleted_but_tracked": deleted_but_tracked,
        "forbidden_tracked": forbidden_tracked,
        "broken_links": disk["broken_links"],
        "empty_resource_dirs": disk["empty_resource_dirs"],
        "version_errors": disk["version_errors"],
        "extra_tracked": extra_tracked,
    }


def _is_unsafe_zip_member(info: zipfile.ZipInfo) -> str | None:
    name = info.filename
    if "\0" in name:
        return "contains NUL byte"
    if name.startswith(("/", "\\")):
        return "absolute path"
    if re.match(r"^[a-zA-Z]:", name):
        return "drive-letter path"
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if ".." in parts:
        return "path traversal '..'"
    mode = (info.external_attr >> 16) & 0o170000
    if mode == stat.S_IFLNK:
        return "symlink entry not allowed in release ZIP"
    return None


def _parse_sha256sums(path: Path, target_filename: str) -> str:
    matches: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = SHA256_LINE_RE.match(line)
        if not m:
            continue
        digest, fname = m.group(1).lower(), Path(m.group(2).strip()).name
        matches[fname] = digest
    if target_filename in matches:
        return matches[target_filename]
    if len(matches) == 1:
        return next(iter(matches.values()))
    raise ValueError(f"Checksum entry for {target_filename!r} not found in {path}")


def check_zip(
    zip_path: Path,
    *,
    repo_root: Path | None = None,
    expected_sha256: str | None = None,
    sha256sums_path: Path | None = None,
    include_optional_existing: bool = True,
) -> dict[str, Any]:
    if not zip_path.is_file():
        raise ValueError(f"ZIP file not found: {zip_path}")

    actual_sha256 = sha256_file(zip_path)
    checksum_errors: list[str] = []
    if expected_sha256 is not None:
        if actual_sha256.lower() != expected_sha256.strip().lower():
            checksum_errors.append(
                f"SHA-256 mismatch: expected {expected_sha256.strip().lower()}, got {actual_sha256}"
            )
    if sha256sums_path is not None:
        try:
            listed = _parse_sha256sums(sha256sums_path, zip_path.name)
            if actual_sha256.lower() != listed:
                checksum_errors.append(
                    f"SHA256SUMS mismatch for {zip_path.name}: expected {listed}, got {actual_sha256}"
                )
        except ValueError as exc:
            checksum_errors.append(str(exc))

    unsafe_paths: list[dict[str, str]] = []
    raw_files: list[tuple[str, zipfile.ZipInfo]] = []
    raw_dirs: list[str] = []
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad_member = zf.testzip()
            if bad_member is not None:
                raise ValueError(f"Corrupt ZIP member CRC: {bad_member}")

            for info in zf.infolist():
                unsafe_reason = _is_unsafe_zip_member(info)
                if unsafe_reason:
                    unsafe_paths.append({"entry": info.filename, "reason": unsafe_reason})
                    continue
                norm = normalize_rel_path(info.filename)
                if info.is_dir():
                    if norm:
                        raw_dirs.append(norm)
                    continue
                raw_files.append((norm, info))

            # Detect optional single top-level wrapper folder (e.g. my-dev-skills/install.py)
            wrapper_prefix = ""
            top_segments = {PurePosixPath(path).parts[0] for path, _ in raw_files if path}
            if len(top_segments) == 1:
                candidate = next(iter(top_segments))
                if (
                    candidate not in FORBIDDEN_DIR_NAMES
                    and all(len(PurePosixPath(path).parts) >= 2 for path, _ in raw_files)
                    and f"{candidate}/install.py" in {path for path, _ in raw_files}
                ):
                    wrapper_prefix = f"{candidate}/"

            entries: dict[str, bytes] = {}
            seen_folded: dict[str, str] = {}
            duplicate_entries: list[str] = []
            forbidden_entries: list[dict[str, str]] = []
            seen_forbidden: set[str] = set()
            for norm_dir in raw_dirs:
                rel_dir = norm_dir[len(wrapper_prefix):] if wrapper_prefix and norm_dir.startswith(wrapper_prefix) else norm_dir
                if not rel_dir:
                    continue
                reason = is_forbidden_path(rel_dir)
                if reason and rel_dir not in seen_forbidden:
                    seen_forbidden.add(rel_dir)
                    forbidden_entries.append({"path": rel_dir, "reason": reason})
            for norm, info in raw_files:
                rel = norm[len(wrapper_prefix):] if wrapper_prefix and norm.startswith(wrapper_prefix) else norm
                folded = rel.casefold()
                if rel in entries or folded in seen_folded:
                    duplicate_entries.append(rel)
                    continue
                seen_folded[folded] = rel
                reason = is_forbidden_path(rel)
                if reason and rel not in seen_forbidden:
                    seen_forbidden.add(rel)
                    forbidden_entries.append({"path": rel, "reason": reason})
                entries[rel] = zf.read(info)
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Invalid ZIP archive ({zip_path}): {exc}") from exc

    present = set(entries.keys())
    required_set = set(static_required_files())
    content_mismatches: list[str] = []
    missing_from_git_tracked: list[str] = []

    if repo_root is not None:
        root = repo_root.resolve()
        disk = collect_required_files(root, include_optional_existing=include_optional_existing)
        required_set.update(disk["required_files"])
        for rel in sorted(required_set & present):
            disk_file = root / rel
            if disk_file.is_file() and sha256_bytes(entries[rel]) != sha256_file(disk_file):
                content_mismatches.append(rel)
        if (root / ".git").exists():
            try:
                tracked = set(git_ls_files(root))
                missing_from_git_tracked = sorted(
                    p for p in (tracked - present) if is_forbidden_path(p) is None
                )
            except ValueError:
                pass

    missing_required = sorted(required_set - present)

    # Verify each skill has non-empty references/ and assets/ inside ZIP
    empty_resource_dirs: list[str] = []
    for skill in SKILLS:
        for sub in ("references", "assets"):
            prefix = f"skills/{skill}/{sub}/"
            if not any(p.startswith(prefix) and is_forbidden_path(p) is None for p in present):
                empty_resource_dirs.append(f"skills/{skill}/{sub}")

    # Verify internal markdown links directly inside ZIP
    broken_links: list[dict[str, str]] = []
    if "README.md" in entries:
        readme_text = entries["README.md"].decode("utf-8", errors="replace")
        for target in _local_links(readme_text):
            resolved = _resolve_posix_relative("README.md", target)
            if not resolved:
                broken_links.append({"doc": "README.md", "target": target, "reason": "escapes archive root"})
            elif resolved not in present and not any(p.startswith(f"{resolved}/") for p in present):
                broken_links.append({"doc": "README.md", "target": target, "reason": "target missing from ZIP"})

    for rel in sorted(present):
        if rel.startswith("skills/") and rel.endswith(".md"):
            parts = PurePosixPath(rel).parts
            if len(parts) < 3 or parts[1] not in SKILLS:
                continue
            skill = parts[1]
            text = entries[rel].decode("utf-8", errors="replace")
            for target in _local_links(text):
                resolved = _resolve_posix_relative(rel, target)
                if not resolved:
                    broken_links.append({"doc": rel, "target": target, "reason": "escapes archive root"})
                elif not resolved.startswith(f"skills/{skill}/"):
                    broken_links.append({"doc": rel, "target": target, "reason": "link leaves skill folder"})
                elif resolved not in present:
                    broken_links.append({"doc": rel, "target": target, "reason": "target missing from ZIP"})

    version_errors: list[str] = []
    if all(f in entries for f in ("VERSION", "README.md", "CHANGELOG.md")):
        version_errors = _check_version_texts(
            entries["VERSION"].decode("utf-8", errors="replace"),
            entries["README.md"].decode("utf-8", errors="replace"),
            entries["CHANGELOG.md"].decode("utf-8", errors="replace"),
        )

    ok = not (
        checksum_errors
        or unsafe_paths
        or duplicate_entries
        or forbidden_entries
        or missing_required
        or content_mismatches
        or missing_from_git_tracked
        or empty_resource_dirs
        or broken_links
        or version_errors
    )
    return {
        "ok": ok,
        "zip_path": str(zip_path),
        "zip_sha256": actual_sha256,
        "wrapper_prefix": wrapper_prefix,
        "entry_count": len(entries),
        "checksum_errors": checksum_errors,
        "unsafe_paths": unsafe_paths,
        "duplicate_entries": sorted(duplicate_entries),
        "forbidden_entries": forbidden_entries,
        "missing_required": missing_required,
        "content_mismatches": sorted(content_mismatches),
        "missing_from_git_tracked": missing_from_git_tracked,
        "empty_resource_dirs": sorted(empty_resource_dirs),
        "broken_links": broken_links,
        "version_errors": version_errors,
    }


def pack_dry_run(
    repo_root: Path,
    out_zip: Path,
    *,
    prefix: str = "",
    from_git: bool = False,
    sha256sums_out: Path | None = None,
    include_optional_existing: bool = True,
) -> dict[str, Any]:
    root = repo_root.resolve()
    if from_git:
        file_list = [p for p in git_ls_files(root) if (root / p).is_file() and is_forbidden_path(p) is None]
    else:
        disk = collect_required_files(root, include_optional_existing=include_optional_existing)
        file_list = [p for p in disk["required_files"] if (root / p).is_file() and is_forbidden_path(p) is None]

    clean_prefix = normalize_rel_path(prefix)
    if clean_prefix:
        clean_prefix += "/"

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(set(file_list)):
            info = zipfile.ZipInfo(filename=f"{clean_prefix}{rel}", date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            zf.writestr(info, (root / rel).read_bytes())

    digest = sha256_file(out_zip)
    if sha256sums_out is not None:
        sha256sums_out.parent.mkdir(parents=True, exist_ok=True)
        sha256sums_out.write_text(f"{digest}  {out_zip.name}\n", encoding="utf-8")

    verification = check_zip(
        out_zip,
        repo_root=root,
        expected_sha256=digest,
        sha256sums_path=sha256sums_out,
        include_optional_existing=include_optional_existing,
    )
    return {
        "ok": verification["ok"],
        "out_zip": str(out_zip),
        "zip_sha256": digest,
        "sha256sums_out": str(sha256sums_out) if sha256sums_out else None,
        "packed_count": len(file_list),
        "from_git": from_git,
        "verification": verification,
    }


def audit_all(
    repo_root: Path,
    *,
    zip_path: Path | None = None,
    sha256sums_path: Path | None = None,
    include_optional_existing: bool = True,
) -> dict[str, Any]:
    root = repo_root.resolve()
    disk = collect_required_files(root, include_optional_existing=include_optional_existing)
    git_report: dict[str, Any] | None = None
    git_available = (root / ".git").exists()
    if git_available:
        git_report = check_git(root, include_optional_existing=include_optional_existing)
    zip_report = (
        check_zip(
            zip_path,
            repo_root=root,
            sha256sums_path=sha256sums_path,
            include_optional_existing=include_optional_existing,
        )
        if zip_path is not None
        else None
    )
    ok = disk["ok"] and (git_report["ok"] if git_report else True) and (zip_report["ok"] if zip_report else True)
    return {
        "ok": ok,
        "repo_root": str(root),
        "git_available": git_available,
        "disk": disk,
        "git": git_report,
        "zip": zip_report,
    }


def _print_result(result: dict[str, Any], as_json: bool, label: str) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    status = "PASS" if result["ok"] else "FAIL"
    print(f"[{status}] {label}")
    for key in (
        "missing_on_disk",
        "untracked_required",
        "deleted_but_tracked",
        "forbidden_tracked",
        "forbidden_on_disk",
        "checksum_errors",
        "unsafe_paths",
        "duplicate_entries",
        "forbidden_entries",
        "missing_required",
        "content_mismatches",
        "missing_from_git_tracked",
        "empty_resource_dirs",
        "broken_links",
        "version_errors",
    ):
        val = result.get(key)
        if val:
            print(f"  - {key}: {val}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_disk = sub.add_parser("check-disk", help="Verify required files, links, and version on disk")
    p_disk.add_argument("--repo", type=Path, default=Path("."))
    p_disk.add_argument("--core-only", action="store_true", help="Exclude optional tools/ and EVALUATION.md")
    p_disk.add_argument("--json", action="store_true")

    p_git = sub.add_parser("check-git", help="Compare git ls-files against actual required files on disk")
    p_git.add_argument("--repo", type=Path, default=Path("."))
    p_git.add_argument("--core-only", action="store_true", help="Exclude optional tools/ and EVALUATION.md")
    p_git.add_argument("--json", action="store_true")

    p_zip = sub.add_parser("check-zip", help="Audit a release ZIP package for missing or forbidden files")
    p_zip.add_argument("--zip", dest="zip_path", type=Path, required=True)
    p_zip.add_argument("--repo", type=Path, default=None, help="Optional repo root for full comparison and hash check")
    p_zip.add_argument("--sha256", default=None, help="Expected hex SHA-256 of the ZIP file")
    p_zip.add_argument("--sha256sums", type=Path, default=None, help="Path to SHA256SUMS.txt")
    p_zip.add_argument("--core-only", action="store_true")
    p_zip.add_argument("--json", action="store_true")

    p_pack = sub.add_parser("pack-dry-run", help="Build a local dry-run ZIP and verify it (no deployment)")
    p_pack.add_argument("--repo", type=Path, default=Path("."))
    p_pack.add_argument("--out", type=Path, required=True)
    p_pack.add_argument("--prefix", default="", help="Optional top-level folder prefix inside ZIP")
    p_pack.add_argument("--from-git", action="store_true", help="Pack files listed by git ls-files")
    p_pack.add_argument("--sha256sums", type=Path, default=None, help="Optional output path for SHA256SUMS.txt")
    p_pack.add_argument("--core-only", action="store_true")
    p_pack.add_argument("--json", action="store_true")

    p_all = sub.add_parser("audit-all", help="Run disk, git (when present), and optional ZIP audit together")
    p_all.add_argument("--repo", type=Path, default=Path("."))
    p_all.add_argument("--zip", dest="zip_path", type=Path, default=None)
    p_all.add_argument("--sha256sums", type=Path, default=None)
    p_all.add_argument("--core-only", action="store_true")
    p_all.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    include_opt = not getattr(args, "core_only", False)
    try:
        if args.command == "check-disk":
            res = collect_required_files(args.repo, include_optional_existing=include_opt)
            _print_result(res, args.json, "check-disk")
            return 0 if res["ok"] else 1
        if args.command == "check-git":
            res = check_git(args.repo, include_optional_existing=include_opt)
            _print_result(res, args.json, "check-git")
            return 0 if res["ok"] else 1
        if args.command == "check-zip":
            res = check_zip(
                args.zip_path,
                repo_root=args.repo,
                expected_sha256=args.sha256,
                sha256sums_path=args.sha256sums,
                include_optional_existing=include_opt,
            )
            _print_result(res, args.json, "check-zip")
            return 0 if res["ok"] else 1
        if args.command == "pack-dry-run":
            res = pack_dry_run(
                args.repo,
                args.out,
                prefix=args.prefix,
                from_git=args.from_git,
                sha256sums_out=args.sha256sums,
                include_optional_existing=include_opt,
            )
            if args.json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                status = "PASS" if res["ok"] else "FAIL"
                print(f"[{status}] pack-dry-run: {res['packed_count']} files -> {res['out_zip']} (sha256={res['zip_sha256']})")
                if not res["ok"]:
                    _print_result(res["verification"], False, "pack-dry-run/verify")
            return 0 if res["ok"] else 1
        if args.command == "audit-all":
            res = audit_all(
                args.repo,
                zip_path=args.zip_path,
                sha256sums_path=args.sha256sums,
                include_optional_existing=include_opt,
            )
            if args.json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                status = "PASS" if res["ok"] else "FAIL"
                print(f"[{status}] audit-all (git_available={res['git_available']})")
                _print_result(res["disk"], False, "disk")
                if res["git"] is not None:
                    _print_result(res["git"], False, "git")
                if res["zip"] is not None:
                    _print_result(res["zip"], False, "zip")
            return 0 if res["ok"] else 1
        return 2
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
