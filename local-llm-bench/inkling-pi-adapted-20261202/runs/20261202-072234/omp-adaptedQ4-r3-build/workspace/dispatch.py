def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")
    by_id = {}
    for jid, dur, deps in jobs:
        by_id[jid] = (dur, deps)
    for jid, dur, deps in jobs:
        for d in deps:
            if d not in by_id:
                raise ValueError(f"missing dependency: {d!r}")
    color = {jid: 0 for jid in by_id}

    def dfs(u):
        color[u] = 1
        for d in by_id[u][1]:
            if color[d] == 1:
                raise ValueError("dependency cycle")
            if color[d] == 0:
                dfs(d)
        color[u] = 2

    for jid in by_id:
        if color[jid] == 0:
            dfs(jid)

    time = 0
    running = []
    starts = {}
    result = {}
    while len(result) < len(by_id):
        running_ids = {j for j, _ in running}
        ready = sorted(
            j for j in by_id
            if j not in result and j not in running_ids
            and all(d in result for d in by_id[j][1])
        )
        free = slots - len(running)
        for j in ready[:free]:
            starts[j] = time
            running.append((j, time + by_id[j][0]))
        if not running:
            break
        next_end = min(e for _, e in running)
        time = next_end
        finished_now = [j for j, e in running if e == time]
        running = [(j, e) for j, e in running if e != time]
        for j in finished_now:
            result[j] = (starts[j], time)
    return result
