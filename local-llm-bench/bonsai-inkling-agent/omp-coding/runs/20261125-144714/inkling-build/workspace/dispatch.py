def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")
    jids = {}
    for jid, dur, deps in jobs:
        jids[jid] = (dur, set(deps))
    for jid, (dur, deps) in jids.items():
        for d in deps:
            if d not in jids:
                raise ValueError(f"missing dependency: {d}")
    # cycle detection (Kahn)
    remaining_deps = {jid: set(deps) for jid, (dur, deps) in jids.items()}
    # iterative Kahn
    from collections import deque
    indegree = {jid: len(deps) for jid, (dur, deps) in jids.items()}
    q = deque([jid for jid, n in indegree.items() if n == 0])
    processed = 0
    while q:
        jid = q.popleft()
        processed += 1
        for other, (dur, deps) in jids.items():
            if jid in deps:
                remaining_deps[other].discard(jid)
                indegree[other] -= 1
                if indegree[other] == 0:
                    q.append(other)
    if processed < len(jids):
        raise ValueError("cycle detected")

    done = set()
    running = []  # (jid, start, end)
    result = {}
    time = 0
    while len(done) < len(jids):
        ready = sorted(jid for jid in jids
                       if jid not in done and jid not in {r[0] for r in running}
                       and jids[jid][1] <= done)
        free = slots - len(running)
        for jid in ready[:free]:
            dur = jids[jid][0]
            running.append((jid, time, time + dur))
        if not running:
            break
        next_time = min(r[2] for r in running)
        for jid, start, end in list(running):
            if end == next_time:
                done.add(jid)
                result[jid] = (start, end)
                running.remove((jid, start, end))
        time = next_time
    return result
