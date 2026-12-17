"""Read-only requirement and scheduling checks. Never launches workers."""
import argparse
from graphlib import TopologicalSorter
import json
from pathlib import Path, PurePosixPath


def strings(items):
    if not isinstance(items, list) or not all(isinstance(v, str) and v.strip() for v in items):
        raise ValueError("Expected a list of nonblank strings")
    return set(items)


def analyze(plan):
    required = strings(plan["required"])
    if not required or not isinstance(plan["tasks"], list):
        raise ValueError("Define required IDs and a task list")
    tasks, graph, files = {}, {}, {}
    for row in plan["tasks"]:
        name = row["id"]
        strings([name])
        if name in tasks:
            raise ValueError("Duplicate task ID")
        tasks[name] = row
        graph[name] = strings(row["after"])
        if row["state"] not in ("pending", "active", "blocked", "done"):
            raise ValueError("Invalid task state")
        if row["state"] == "done":
            strings([row["evidence"]])
        if not strings(row["covers"]) <= required:
            raise ValueError("Unknown requirement")
        paths = strings(row["files"])
        if not paths:
            raise ValueError("Declare owned files")
        files[name] = set()
        for path in paths:
            p = PurePosixPath(path.replace(chr(92), "/").casefold())
            if p.is_absolute() or not p.parts or ".." in p.parts or ":" in path:
                raise ValueError("Use repository-relative file names")
            files[name].add(str(p))
    order = list(TopologicalSorter(graph).static_order())
    if set(order) != set(tasks):
        raise ValueError("Unknown dependency")
    done, busy, ready, covered = set(), set(), [], set()
    for name in order:
        row = tasks[name]
        if row["state"] in ("active", "done") and not graph[name] <= done:
            raise ValueError("Prerequisite incomplete: " + name)
        if row["state"] == "done":
            done.add(name)
            covered.update(row["covers"])
        if row["state"] == "active":
            if busy & files[name]:
                raise ValueError("Overlapping active writers")
            busy.update(files[name])
    for name in order:
        if tasks[name]["state"] == "pending" and graph[name] <= done and not busy & files[name]:
            ready.append(name)
            busy.update(files[name])
    return {"ready": ready, "unverified": sorted(required-covered),
            "remaining": sorted(set(tasks)-done),
            "ready_for_review": required == covered and len(done) == len(tasks)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(json.loads(args.plan.read_text(encoding="utf-8-sig"))), ensure_ascii=False))
    except (OSError, KeyError, TypeError, ValueError) as err:
        parser.error(str(err))
