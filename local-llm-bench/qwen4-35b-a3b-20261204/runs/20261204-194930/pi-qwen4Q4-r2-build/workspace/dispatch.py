"""Non-preemptive dependency-aware scheduler (stdlib only)."""


def schedule(jobs, slots):
    """Map each job id to a (start, end) integer-time tuple.

    jobs: iterable of (id, duration, dependencies) tuples.
    slots: number of parallel execution slots (must be >= 1).

    Semantics:
    - Time starts at 0; jobs never run in parallel beyond `slots`.
    - At each event instant, all jobs ending at that instant finish first,
      then every free slot is filled with ready jobs in lexicographic id order.
    - Slots are never held open for jobs that are not ready yet.
    - Input is never mutated.

    Raises ValueError for: slots < 1, unknown dependency ids, and dependency
    cycles (even when independent jobs would form a valid schedule).
    """
    if slots < 1:
        raise ValueError("slots must be >= 1")

    # Copy the input; never mutate the caller's data.
    ids = [job[0] for job in jobs]
    durations = {}
    deps = {}
    for jid, dur, dep_list in jobs:
        durations[jid] = dur
        deps[jid] = list(dep_list)

    id_set = set(ids)
    for jid, dep_list in deps.items():
        for dep in dep_list:
            if dep not in id_set:
                raise ValueError(f"missing dependency {dep!r} for job {jid!r}")

    remaining = {jid: len(dep_list) for jid, dep_list in deps.items()}
    dependents = {jid: [] for jid in ids}
    for jid, dep_list in deps.items():
        for dep in dep_list:
            dependents[dep].append(jid)

    result = {}
    ready = sorted(jid for jid in ids if remaining[jid] == 0)
    free_slots = slots
    running = {}  # id -> end time
    finished = 0
    t = 0

    while finished < len(ids):
        if not running:
            if not ready:
                # Jobs remain but nothing can ever start: dependency cycle.
                raise ValueError("dependency cycle detected")
            # Nothing to wait for: start everything possible right now.
        else:
            # Advance to the next instant where a completion happens.
            t = min(running.values())

        # 1) Apply all completions at this instant first.
        for jid in [j for j, end in running.items() if end <= t]:
            del running[jid]
            free_slots += 1
            finished += 1
            for nxt in dependents[jid]:
                remaining[nxt] -= 1
                if remaining[nxt] == 0:
                    ready.append(nxt)
            ready.sort()

        # 2) Then fill every free slot with ready jobs, lexicographic order.
        while free_slots > 0 and ready:
            jid = ready.pop(0)
            result[jid] = (t, t + durations[jid])
            running[jid] = t + durations[jid]
            free_slots -= 1

    return result
