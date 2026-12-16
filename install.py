"""Link the seven bundled skills. Never replace an occupied destination."""
import argparse
import os
from pathlib import Path
import stat
import sys

SKILLS = ("dev-council", "reverse-spec", "build-verify", "evolve-maintain",
          "independent-review", "project-memory", "self-improvement")
TARGETS = {"claude": ".claude/skills", "codex": ".agents/skills",
           "antigravity": ".gemini/config/skills"}


def target_roots(target, workspace):
    if target == "workspace":
        if not workspace or not workspace.is_dir():
            raise ValueError("workspace requires an existing project directory")
        return [workspace.resolve() / TARGETS["codex"]]
    if workspace is not None:
        raise ValueError("Only workspace accepts a project path")
    return [Path.home() / path for name, path in TARGETS.items()
            if target in ("all", name)]


def is_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or (
        os.name == "nt" and info.st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def create_link(source, dest):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(source), str(dest))
    else:
        dest.symlink_to(source, target_is_directory=True)


def requires_directory(dest):
    return dest.parent.parts[-3:] == (".gemini", "config", "skills")


def verify_link(source, dest):
    if requires_directory(dest):
        if is_link(dest) or not dest.is_dir():
            raise ValueError(f"Antigravity requires a real skill directory: {dest}")
        if (dest / "SKILL.md").read_bytes() != (source / "SKILL.md").read_bytes():
            raise ValueError(f"Outdated skill at {dest}")
        for child in source.iterdir():
            if child.is_dir() and not (dest / child.name).samefile(child):
                raise ValueError(f"Broken resource link in {dest}")
        return
    if not is_link(dest) or not dest.samefile(source) or not (dest / "SKILL.md").is_file():
        raise ValueError(f"Expected a working skill link at {dest} -> {source}")


def install(bundle, roots, verify=False):
    plan = []
    conflicts = []
    for name in SKILLS:
        source = bundle / name
        if not (source / "SKILL.md").is_file():
            raise ValueError(f"Incomplete bundle: {source}")
        for root in roots:
            dest = root / name
            if verify:
                verify_link(source, dest)
            elif os.path.lexists(dest):
                conflicts.append(str(dest))
            plan.append((source, dest))
    if conflicts:
        raise FileExistsError("Occupied destinations:\n" + "\n".join(conflicts))
    if verify:
        return len(plan)

    created = []

    def remember(path):
        created.append((path, path.lstat()))

    try:
        for source, dest in plan:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if requires_directory(dest):
                # Antigravity discovery skips junctions at the skill root.
                dest.mkdir()
                remember(dest)
                entry = dest / "SKILL.md"
                with entry.open("xb") as stream:
                    remember(entry)
                    stream.write((source / "SKILL.md").read_bytes())
                for child in source.iterdir():
                    if child.is_dir():
                        create_link(child, dest / child.name)
                        remember(dest / child.name)
            else:
                create_link(source, dest)
                remember(dest)
            verify_link(source, dest)
    except BaseException:
        for dest, identity in reversed(created):
            try:
                if os.path.samestat(identity, dest.lstat()):
                    if stat.S_ISDIR(identity.st_mode):
                        dest.rmdir()
                    else:
                        dest.unlink()
            except OSError as error:
                print(f"Rollback failed for {dest}: {error}", file=sys.stderr)
        raise
    return len(plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default="all", choices=[*TARGETS, "all", "workspace"])
    parser.add_argument("workspace", nargs="?", type=Path)
    parser.add_argument("--verify", action="store_true", help="Check installed links without writing")
    args = parser.parse_args()
    try:
        roots = target_roots(args.target, args.workspace)
        count = install(Path(__file__).resolve().parent / "skills", roots, args.verify)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Installation check failed: {error}\n")
    print(f"Verified {count} skills across {len(roots)} destinations.")


if __name__ == "__main__":
    main()
