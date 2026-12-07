def schedule(jobs, slots):
    if slots < 1:
        raise ValueError('slots must be >= 1')
    by_id = {}
    for jid, dur, deps in jobs:
        by_id[jid] = (dur, deps)
    for jid, dur, deps in jobs:
        for d in deps:
            if d not in by_id:
                raise ValueError('missing dependency: %s' % d)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {jid: WHITE for jid in by_id}

    def dfs(u):
        color[u] = GRAY
        for d in by_id[u][1]:
            if color[d] == GRAY:
                raise ValueError('cycle detected')
            if color[d] == WHITE:
                dfs(d)
        color[u] = BLACK

    for jid in by_id:
        if color[jid] == WHITE:
            dfs(jid)

    result = {}
    finished = set()
    running = []
    pending = set(by_id)
    time = 0
    while pending or running:
        empty = slots - len(running)
        ready = sorted(j for j in pending if all(d in finished for d in by_id[j][1]))
        for j in ready[:empty]:
            dur = by_id[j][0]
            result[j] = (time, time + dur)
            pending.discard(j)
            running.append((j, time + dur))
        if not running:
            raise ValueError('deadlock')
        t = min(e for _, e in running)
        time = t
        finished.update(j for j, e in running if e == time)
        running = [(j, e) for j, e in running if e > time]
    return result
