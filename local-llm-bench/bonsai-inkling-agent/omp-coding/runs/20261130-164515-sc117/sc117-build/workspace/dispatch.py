def schedule(jobs, slots):
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be >= 1")

    dur, deps = {}, {}
    for jid, d, dl in jobs:
        dur[jid] = d
        deps[jid] = set(dl)
    ids = set(dur)

    for jid, dl in deps.items():
        if not dl <= ids:
            raise ValueError(f"missing dependency for {jid}")

    # cycle check (Kahn): independent normal parts must not hide a cycle
    indeg = {j: len(deps[j]) for j in deps}
    dependents = {j: [] for j in deps}
    for j, dl in deps.items():
        for d in dl:
            dependents[d].append(j)
    q = [j for j in deps if indeg[j] == 0]
    seen = 0
    while q:
        n = q.pop()
        seen += 1
        for m in dependents[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                q.append(m)
    if seen != len(deps):
        raise ValueError("cycle detected")

    result, completed, pending = set(), set(), dict.fromkeys(dur)
    running = {}
    t = 0
    while pending or running:
        free = slots - len(running)
        if free > 0:
            ready = sorted(j for j in pending if deps[j] <= completed)
            for j in ready[:free]:
                end = t + dur[j]
                result.add((j, t, end))
                running[j] = end
                del pending[j]
        if not running:
            break  # pending not empty with nothing running: unreachable post-cycle-check
        t = min(running.values())
        for j in [k for k, v in running.items() if v == t]:
            completed.add(j)
            del running[j]

    return {j: (s, e) for j, s, e in result}
