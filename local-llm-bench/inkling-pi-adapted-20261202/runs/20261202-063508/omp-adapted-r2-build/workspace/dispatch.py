def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")
    data = {}
    for job in jobs:
        id, duration, deps = job
        if not isinstance(id, str) or id in data:
            raise ValueError(f"duplicate or invalid job id: {id!r}")
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError(f"duration must be a positive int: {duration!r}")
        data[id] = (duration, list(deps))
    for id, (_, deps) in data.items():
        for d in deps:
            if d not in data:
                raise ValueError(f"missing dependency {d!r} for {id!r}")
    # cycle check (Kahn)
    indegree = {id: len(deps) for id, (_, deps) in data.items()}
    from collections import deque
    q = deque(id for id, (_, deps) in data.items() if not deps)
    processed = 0
    rev = {d: [] for d in data}
    for id, (_, deps) in data.items():
        for d in deps:
            rev[d].append(id)
    while q:
        cur = q.popleft()
        processed += 1
        for child in rev[cur]:
            indegree[child] -= 1
            if indegree[child] == 0:
                q.append(child)
    if processed < len(data):
        raise ValueError("dependency cycle detected")

    result = {}
    remaining = dict(data)
    running = []  # (id, end)
    finished = set()
    t = 0
    while remaining or running:
        ready = [id for id, (_, deps) in remaining.items() if all(d in finished for d in deps)]
        free = slots - len(running)
        for id in sorted(ready)[:free]:
            dur = remaining[id][0]
            result[id] = (t, t + dur)
            running.append((id, t + dur))
            del remaining[id]
        if not running:
            break
        next_end = min(e for _, e in running)
        for id, end in running:
            if end == next_end:
                finished.add(id)
        running = [(id, e) for id, e in running if e != next_end]
        t = next_end
    return result
