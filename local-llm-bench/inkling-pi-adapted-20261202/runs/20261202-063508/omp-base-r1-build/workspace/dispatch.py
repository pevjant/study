from collections import deque


def schedule(jobs, slots):
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be an integer >= 1")

    by_id = {}
    for item in jobs:
        jid, duration, deps = item
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if jid in by_id:
            raise ValueError("duplicate job id: " + jid)
        deps = list(deps)
        if any(not isinstance(d, str) for d in deps):
            raise ValueError("dependency ids must be strings")
        by_id[jid] = (duration, deps)

    missing = {d for duration, deps in by_id.values() for d in deps if d not in by_id}
    if missing:
        raise ValueError("missing dependency ids: " + ", ".join(sorted(missing)))

    indeg = {jid: len(set(deps)) for jid, (duration, deps) in by_id.items()}
    dependents = {jid: [] for jid in by_id}
    for jid, (duration, deps) in by_id.items():
        for d in set(deps):
            dependents[d].append(jid)
    q = deque(jid for jid, n in indeg.items() if n == 0)
    seen = 0
    while q:
        jid = q.popleft()
        seen += 1
        for j in dependents[jid]:
            indeg[j] -= 1
            if indeg[j] == 0:
                q.append(j)
    if seen < len(by_id):
        raise ValueError("dependency cycle detected")

    remaining = dict(by_id)
    done = set()
    active = {}
    result = {}
    time = 0
    while remaining or active:
        while len(active) < slots:
            ready = sorted(jid for jid, (duration, deps) in remaining.items() if all(d in done for d in deps))
            if not ready:
                break
            jid = ready[0]
            duration, deps = remaining.pop(jid)
            active[jid] = time + duration
            result[jid] = (time, time + duration)
        if not active:
            break
        time = min(active.values())
        for jid in [j for j, end in active.items() if end == time]:
            del active[jid]
            done.add(jid)
    return result
