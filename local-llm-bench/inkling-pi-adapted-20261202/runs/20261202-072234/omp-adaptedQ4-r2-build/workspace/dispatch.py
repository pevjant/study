def schedule(jobs, slots):
    if slots < 1:
        raise ValueError('slots must be >= 1')

    durations = {}
    deps = {}
    for item in jobs:
        jid, duration, dependencies = item
        durations[jid] = duration
        deps[jid] = list(dependencies)

    for jid, dependencies in deps.items():
        for d in dependencies:
            if d not in deps:
                raise ValueError('missing dependency: %s' % d)

    indegree = {jid: len(d) for jid, d in deps.items()}
    dependents = {jid: [] for jid in deps}
    for jid, dependencies in deps.items():
        for d in dependencies:
            dependents[d].append(jid)
    ready = [jid for jid, deg in indegree.items() if deg == 0]
    seen = 0
    while ready:
        jid = ready.pop()
        seen += 1
        for dependent in dependents[jid]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                ready.append(dependent)
    if seen != len(deps):
        raise ValueError('cycle detected')

    remaining = dict(deps)
    completed = set()
    active = {}
    result = {}
    time = 0
    while remaining:
        t = min(active.values()) if active else time
        time = t
        for jid in [jid for jid, end in active.items() if end == t]:
            completed.add(jid)
            del active[jid]
        ready = [jid for jid in remaining if all(d in completed for d in deps[jid])]
        ready.sort()
        for jid in ready[:slots - len(active)]:
            dur = durations[jid]
            result[jid] = (t, t + dur)
            active[jid] = t + dur
            del remaining[jid]

    return result
