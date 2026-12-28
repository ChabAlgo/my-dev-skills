"""Read one decision graph from stdin. No persistence, model calls or approval."""
from graphlib import TopologicalSorter
import json
import sys


def require(condition):
    if not condition:
        raise ValueError("Invalid decision graph or answer")


def advance(data):
    require(isinstance(data, dict) and set(data) <= {"nodes", "answers", "changes", "asked", "conflicts", "batch_size"})
    size = data.get("batch_size", 3)
    require(type(size) is int and size > 0)
    rows = data.get("nodes")
    require(isinstance(rows, list) and rows)
    nodes, graph = {}, {}
    for row in rows:
        require(isinstance(row, dict) and set(row) <= {"id", "choices", "when"})
        key, choices = row.get("id"), row.get("choices")
        require(isinstance(key, str) and key.strip() and key not in nodes)
        require(isinstance(choices, list) and len(choices) >= 2)
        require(all(isinstance(x, str) and x.strip() for x in choices))
        require(len(choices) == len(set(choices)))
        when = row.get("when", {})
        require(isinstance(when, dict))
        nodes[key] = choices
        graph[key] = when
    for when in graph.values():
        for parent, value in when.items():
            require(parent in nodes and value in nodes[parent])
    order = list(TopologicalSorter(graph).static_order())
    answers = dict()
    for field in ("answers", "changes"):
        batch = data.get(field, {})
        require(isinstance(batch, dict))
        for key, value in batch.items():
            require(key in nodes and value in nodes[key])

    def active(key):
        return all(answers.get(p) == expected for p, expected in graph[key].items())

    previous = data.get("answers", {})
    for key in order:
        if key in previous:
            require(active(key))
            answers[key] = previous[key]
    changes = data.get("changes", {})
    # Only independent questions available before this reply can be answered together.
    require(all(active(key) for key in changes))
    answers.update(changes)

    def ids(field):
        values = data.get(field, [])
        require(isinstance(values, list))
        require(all(isinstance(k, str) and k in nodes for k in values))
        return set(values)

    asked, conflicts = ids("asked"), ids("conflicts")
    # A disputed answer cannot enable its dependent questions.
    require(not conflicts.intersection(changes))
    for key in order:
        if key in conflicts or not active(key):
            require(key not in changes)
            answers.pop(key, None)

    pending = [k for k in nodes if active(k) and k not in answers]
    urgent = [k for k in pending if k in conflicts]
    fresh = [k for k in pending if k not in conflicts and k not in asked]
    waiting = [k for k in pending if k in asked and k not in conflicts]
    queue = urgent + fresh + waiting
    # Do not repeat unanswered questions while there is new ground to cover.
    now = (urgent + fresh or waiting)[:size]
    return dict(answers=answers, discarded=sorted(previous.keys() - answers.keys()),
                ask=now, remaining=len(queue) - len(now), no_open_questions=not pending,
                waiting=waiting, conflicts=urgent,
                inactive=[k for k in nodes if not active(k)])


if __name__ == "__main__":
    try:
        print(json.dumps(advance(json.load(sys.stdin)), ensure_ascii=False))
    except ValueError as exc:
        sys.exit(str(exc))
