def schedule(jobs, slots):
    """
    jobs: (id, duration, dependencies) tuples.
    Returns {job_id: (start, end)} using integer time, starting at 0.
    """
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be a positive integer")
    if jobs is None:
        raise ValueError("jobs must be a list of (id, duration, dependencies) tuples")

    by_id = {}
    durations = {}
    deps = {}
    for item in jobs:
        try:
            jid, duration, deps_list = item
        except Exception:
            raise ValueError(
                "each job must be a (id, duration, dependencies) tuple"
            ) from None
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError("duration must be a positive integer")
        try:
            dep_set = set(deps_list)
        except Exception:
            raise ValueError("dependencies must be a list of strings") from None
        if any(not isinstance(d, str) for d in dep_set):
            raise ValueError("dependencies must be a list of strings")
        if jid in by_id:
            raise ValueError(f"duplicate job id: {jid!r}")
        by_id[jid] = True
        durations[jid] = duration
        deps[jid] = dep_set

    # missing dependency ids
    for jid, ds in deps.items():
        for d in ds:
            if d not in by_id:
                raise ValueError(f"unknown dependency {d!r} for job {jid!r}")

    dependents = {jid: [] for jid in by_id}
    for jid, ds in deps.items():
        for d in ds:
            dependents[d].append(jid)

    # cycle detection (Kahn's algorithm)
    remaining = {jid: len(ds) for jid, ds in deps.items()}
    queue = [jid for jid, c in remaining.items() if c == 0]
    processed = 0
    while queue:
        jid = queue.pop()
        processed += 1
        for other in dependents[jid]:
            remaining[other] -= 1
            if remaining[other] == 0:
                queue.append(other)
    if processed < len(deps):
        raise ValueError("dependency cycle detected")

    # simulation
    deps_remaining = {jid: set(ds) for jid, ds in deps.items()}
    running = {}  # jid -> end_time
    starts = {}
    result = {}
    t = 0
    completed = 0
    total = len(deps)

    while completed < total:
        # reflect all jobs ending at t
        ending = [jid for jid, end in running.items() if end == t]
        for jid in ending:
            del running[jid]
            result[jid] = (starts[jid], t)
            completed += 1
            for other in dependents[jid]:
                deps_remaining[other].discard(jid)

        if completed == total:
            break

        empty_slots = slots - len(running)
        ready = [
            jid
            for jid in deps_remaining
            if not deps_remaining[jid]
            and jid not in running
            and jid not in result
        ]
        for jid in sorted(ready)[:empty_slots]:
            starts[jid] = t
            running[jid] = t + durations[jid]

        if not running:
            raise ValueError("unable to schedule remaining jobs")

        t = min(running.values())

    return result
