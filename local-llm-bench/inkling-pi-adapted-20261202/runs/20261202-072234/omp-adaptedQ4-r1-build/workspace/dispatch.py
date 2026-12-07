def schedule(jobs, slots):
    if not isinstance(slots, int) or slots < 1:
        raise ValueError("slots must be an integer >= 1")
    if not isinstance(jobs, list):
        raise ValueError("jobs must be a list")

    dur = {}
    deps = {}
    for item in jobs:
        if not (isinstance(item, tuple) and len(item) == 3):
            raise ValueError("each job must be a (id, duration, dependencies) tuple")
        jid, d, ds = item[0], item[1], item[2]
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if not isinstance(d, int) or isinstance(d, bool) or d < 1:
            raise ValueError("duration must be a positive integer")
        if jid in dur:
            raise ValueError(f"duplicate job id: {jid!r}")
        if not isinstance(ds, list):
            raise ValueError("dependencies must be a list")
        dur[jid] = d
        deps[jid] = list(ds)

    for jid, ds in deps.items():
        for ddep in ds:
            if ddep not in dur:
                raise ValueError(f"missing dependency {ddep!r} for job {jid!r}")

    # Kahn cycle check
    remaining_deps = {j: list(ds) for j, ds in deps.items()}
    in_deg = {j: len(ds) for j, ds in remaining_deps.items()}
    queue = [j for j, n in in_deg.items() if n == 0]
    removed = 0
    while queue:
        j = queue.pop()
        removed += 1
        for other, ds in remaining_deps.items():
            if j in ds:
                remaining_deps[other].remove(j)
                in_deg[other] -= 1
                if in_deg[other] == 0:
                    queue.append(other)
    if removed != len(dur):
        raise ValueError("dependency cycle detected")

    result = {}
    running = {}  # jid -> (start, end)
    done = set()
    t = 0
    while len(done) < len(dur):
        for jid, (s, e) in list(running.items()):
            if e == t:
                done.add(jid)
                del running[jid]
        ready = sorted(j for j in dur if j not in running and j not in done
                       and all(d in done for d in deps[j]))
        for jid in ready[:slots - len(running)]:
            running[jid] = (t, t + dur[jid])
            result[jid] = (t, t + dur[jid])
        if not running:
            break
        t = min(e for (s, e) in running.values())

    return result
