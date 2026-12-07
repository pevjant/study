import heapq


def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")

    jobs = list(jobs)
    ids = [cid for cid, _, _ in jobs]
    id_set = set(ids)
    deps = {cid: list(ds) for cid, _, ds in jobs}
    for cid, ds in deps.items():
        for d in ds:
            if d not in id_set:
                raise ValueError(f"missing dependency: {d!r}")

    indeg = {cid: len(set(ds)) for cid, ds in deps.items()}
    rev = {cid: [] for cid in deps}
    for cid, ds in deps.items():
        for d in set(ds):
            rev[d].append(cid)
    stack = [cid for cid, n in indeg.items() if n == 0]
    seen = 0
    while stack:
        cid = stack.pop()
        seen += 1
        for nxt in rev[cid]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                stack.append(nxt)
    if seen != len(deps):
        raise ValueError("cycle detected")

    remaining = {cid: {'duration': dur, 'deps': set(ds)} for cid, dur, ds in jobs}
    done = set()
    running = []
    result = {}
    time = 0
    while remaining or running:
        free = slots - len(running)
        ready = sorted(cid for cid, info in remaining.items()
                       if info['deps'] <= done)
        for cid in ready[:free]:
            info = remaining.pop(cid)
            result[cid] = (time, time + info['duration'])
            heapq.heappush(running, (time + info['duration'], cid))
        if not running:
            if remaining:
                raise ValueError("cycle detected")
            break
        end, cid = heapq.heappop(running)
        time = end
        done.add(cid)
    return result
