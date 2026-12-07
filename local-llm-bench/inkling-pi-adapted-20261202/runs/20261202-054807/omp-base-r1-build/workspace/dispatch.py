def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")

    data = {}
    for jid, duration, dependencies in jobs:
        data[jid] = (duration, list(dependencies))
    for jid, (duration, deps) in data.items():
        for d in deps:
            if d not in data:
                raise ValueError(f"missing dependency: {d}")

    WHITE, GRAY = 0, 1
    color = {j: WHITE for j in data}
    for start in list(data):
        if color[start] != WHITE:
            continue
        color[start] = GRAY
        stack = [(start, iter(data[start][1]))]
        while stack:
            node, it = stack[-1]
            advanced = False
            for dep in it:
                if color[dep] == GRAY:
                    raise ValueError("dependency cycle")
                if color[dep] == WHITE:
                    color[dep] = GRAY
                    stack.append((dep, iter(data[dep][1])))
                    advanced = True
                    break
            if advanced:
                continue
            stack.pop()
            color[node] = 2

    time = 0
    finished = set()
    active = {}
    results = {}
    remaining = len(data)
    while remaining > 0:
        for j in [j for j, e in active.items() if e == time]:
            del active[j]
            finished.add(j)
            remaining -= 1
        ready = sorted(j for j in data
                       if j not in finished and j not in active
                       and all(d in finished for d in data[j][1]))
        free = slots - len(active)
        for j in ready:
            if free <= 0:
                break
            dur = data[j][0]
            results[j] = (time, time + dur)
            active[j] = time + dur
            free -= 1
        if remaining == 0:
            break
        if not active:
            raise ValueError("unreachable: no active jobs and nothing ready")
        time = min(active.values())
    return results
