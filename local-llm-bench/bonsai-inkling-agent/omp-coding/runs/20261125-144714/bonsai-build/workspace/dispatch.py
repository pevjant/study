def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be at least 1")

    jobs_map = {}
    for jid, dur, deps in jobs:
        jobs_map[jid] = (dur, deps)

    for jid, (dur, deps) in jobs_map.items():
        for d in deps:
            if d not in jobs_map:
                raise ValueError(f"job '{jid}' depends on unknown job '{d}'")

    # Cycle detection via Kahn's algorithm.
    remaining = {jid: len(deps) for jid, (dur, deps) in jobs_map.items()}
    dependents = {jid: [] for jid in jobs_map}
    for jid, (dur, deps) in jobs_map.items():
        for d in deps:
            dependents[d].append(jid)

    queue = [jid for jid, r in remaining.items() if r == 0]
    processed = 0
    while queue:
        node = queue.pop(0)
        processed += 1
        for dependent in dependents[node]:
            remaining[dependent] -= 1
            if remaining[dependent] == 0:
                queue.append(dependent)
    if processed != len(jobs_map):
        raise ValueError("dependency cycle detected")

    scheduled = {}
    running = []   # (end_time, id)
    completed = set()
    t = 0
    total = len(jobs_map)

    while len(scheduled) < total:
        ready = [
            jid for jid, (dur, deps) in jobs_map.items()
            if jid not in scheduled and all(d in completed for d in deps)
        ]
        ready.sort()
        empty = slots - len(running)
        for jid in ready[:empty]:
            dur = jobs_map[jid][0]
            scheduled[jid] = (t, t + dur)
            running.append((t + dur, jid))
        if not running:
            break  # safety net; unreachable without a cycle
        t = min(end for end, _ in running)
        for end, jid in running:
            if end == t:
                completed.add(jid)
        running = [r for r in running if r[0] != t]

    return scheduled
