"""Read-only requirement and scheduling checks. Never launches workers."""
import argparse
import math
import council_runtime as runtime
from graphlib import TopologicalSorter
import json
from pathlib import Path, PurePosixPath


def strings(items):
    if not isinstance(items, list) or not all(isinstance(v, str) and v.strip() for v in items):
        raise ValueError("Expected a list of nonblank strings")
    return set(items)


def budget(plan):
    limits = plan.get("limits", {})
    history = plan.get("history", [])
    units = ("calls", "seconds", "tokens", "questions")
    if not isinstance(limits, dict) or set(limits) - set(units) or not isinstance(history, list):
        raise ValueError("Invalid budget")
    if not all(isinstance(entry, dict) for entry in history):
        raise ValueError("Invalid history")
    totals, pause = {}, []
    for unit in units:
        values = [item.get(unit) for item in history]
        numbers = [v for v in values if v is not None]
        if unit in limits:
            numbers.append(limits[unit])
        if any(type(v) not in (int, float) or v < 0 or not math.isfinite(v) for v in numbers):
            raise ValueError("Invalid budget amount")
        totals[unit] = None if None in values else sum(values)
        if unit in limits and (totals[unit] is None or totals[unit] >= limits[unit]):
            pause.append(unit)
    if len(history) >= 2 and history[-1].get("failure") and history[-1]["failure"] == history[-2].get("failure"):
        pause.append("change-strategy")
    if any(h.get("effect") == "unknown" for h in history):
        pause.append("reconcile-effect")
    if plan.get("track_retries") is True:
        retries = [entry.get("retry") for entry in history]
        if any(v is not None and (type(v) is not int or v < 0) for v in retries):
            raise ValueError("Invalid retry count")
        totals["retry"] = None if None in retries else sum(retries)
    return totals, pause


def analyze(plan, cwd=None):
    cwd = (cwd or Path.cwd()).resolve()
    required = strings(plan["required"])
    evidence, uncertain = {}, set()
    criteria = plan.get("criteria", {})
    if not isinstance(criteria, dict) or not all(isinstance(v, dict) for v in criteria.values()):
        raise ValueError("Expected criteria keyed by requirement ID")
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
    # One Git observation per evidence directory in this analysis only.
    # Each directory has its own exclusion for untracked files.
    snapshots = {}

    def observe(folder):
        key = str(folder)
        if key not in snapshots:
            snapshots[key] = runtime.snapshot(cwd, None, folder)
        return snapshots[key]

    for name in order:
        row = tasks[name]
        if row["state"] in ("active", "done") and not graph[name] <= done:
            raise ValueError("Prerequisite incomplete: " + name)
        if row["state"] == "done":
            done.add(name)
            covered.update(row["covers"])
            evidence[name] = runtime.current_evidence((cwd / row["evidence"]).resolve(), cwd, row["covers"], criteria, observe=observe)
            if evidence[name] != "current":
                uncertain.update(row["covers"])
        if row["state"] == "active":
            if busy & files[name]:
                raise ValueError("Overlapping active writers")
            busy.update(files[name])
    for name in order:
        if tasks[name]["state"] == "pending" and graph[name] <= done and not busy & files[name]:
            ready.append(name)
            busy.update(files[name])
    for item in required:
        rule = criteria.get(item, {})
        if not all(isinstance(rule.get(k), str) and rule[k].strip() for k in ("expect", "forbid")):
            uncertain.add(item)
    missing = sorted((required - covered) | uncertain)
    totals, pause = budget(plan)
    return {"usage": totals, "pause": pause, "ready": [] if pause else ready, "unverified": missing, "evidence": evidence,
            "ready_for_acceptance": "reconcile-effect" not in pause and not missing
                                    and all(state == "current" for state in evidence.values())
                                    and len(done) == len(tasks),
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
