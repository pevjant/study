import heapq


def schedule(jobs, slots):
    if slots < 1:
        raise ValueError('slots must be >= 1')
    dur = {}
    deps = {}
    for jid, d, ds in jobs:
        dur[jid] = d
        deps[jid] = list(ds)
    idset = set(deps)
    for jid, ds in deps.items():
        for d in ds:
            if d not in idset:
                raise ValueError('missing dependency: %s' % d)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {jid: WHITE for jid in deps}

    def dfs(u):
        color[u] = GRAY
        for v in deps[u]:
            if color[v] == GRAY:
                raise ValueError('dependency cycle')
            if color[v] == WHITE:
                dfs(v)
        color[u] = BLACK

    for jid in deps:
        if color[jid] == WHITE:
            dfs(jid)

    dependents = {}
    unmet = {}
    for jid, ds in deps.items():
        unmet[jid] = set(ds)
        for d in ds:
            dependents.setdefault(d, []).append(jid)

    ready = sorted(jid for jid, ds in deps.items() if not ds)
    heap = []
    result = {}
    t = 0
    remaining = len(deps)
    while remaining:
        while len(heap) < slots and ready:
            jid = ready.pop(0)
            start = t
            end = start + dur[jid]
            result[jid] = (start, end)
            heapq.heappush(heap, (end, jid))
        if not heap:
            break
        t = heap[0][0]
        while heap and heap[0][0] == t:
            jid = heapq.heappop(heap)[1]
            remaining -= 1
            for w in dependents.get(jid, ()):
                unmet[w].discard(jid)
                if not unmet[w]:
                    ready.append(w)
            ready.sort()
    return result
