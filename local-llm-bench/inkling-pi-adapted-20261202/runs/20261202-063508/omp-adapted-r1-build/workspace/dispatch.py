def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")
    by_id = {}
    deps = {}
    for jid, dur, ds in jobs:
        by_id[jid] = dur
        deps[jid] = set(ds)
    for jid, ds in deps.items():
        for d in ds:
            if d not in by_id:
                raise ValueError(f"missing dependency: {d}")
    # cycle check via Kahn
    remaining = {jid: len(ds) for jid, ds in deps.items()}
    indegree = dict(remaining)
    dependents = {jid: [] for jid in deps}
    for jid, ds in deps.items():
        for d in ds:
            dependents[d].append(jid)
    ready_ids = [jid for jid, n in remaining.items() if n == 0]
    processed = 0
    while ready_ids:
        cur = ready_ids.pop()
        processed += 1
        for dep in dependents[cur]:
            indegree[dep] -= 1
            if indegree[dep] == 0:
                ready_ids.append(dep)
    if processed < len(by_id):
        raise ValueError("cycle detected")
    # scheduling
    result = {}
    running = {}  # jid -> end
    ready = sorted(jid for jid, n in remaining.items() if n == 0)
    time = 0
    pending_deps = {jid: len(ds) for jid, ds in deps.items()}
    while len(result) < len(by_id):
        # release jobs ending now
        for jid, end in list(running.items()):
            if end == time:
                del running[jid]
                for dep in dependents[jid]:
                    pending_deps[dep] -= 1
                    if pending_deps[dep] == 0:
                        ready.append(dep)
        free = slots - len(running)
        if free > 0 and ready:
            ready.sort()
            started = ready[:free]
            ready = ready[free:]
            for jid in started:
                start = time
                end = time + by_id[jid]
                result[jid] = (start, end)
                running[jid] = end
        if running:
            time = min(running.values())
        else:
            break
    return result
