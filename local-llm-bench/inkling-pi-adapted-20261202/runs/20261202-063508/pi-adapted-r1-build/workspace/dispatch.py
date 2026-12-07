def schedule(jobs, slots):
    """Assign integer start/end times to jobs under a slot limit.

    jobs: list of (id, duration, dependencies) tuples.
    slots: number of concurrent jobs (>= 1).

    Returns dict {id: (start, end)}.
    """
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be an integer >= 1")

    dur = {}
    deps = {}
    order = []
    for item in jobs:
        jid, d, dep = item
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if jid in dur:
            raise ValueError("duplicate job id: %r" % jid)
        if not isinstance(d, int) or isinstance(d, bool) or d < 1:
            raise ValueError("duration must be a positive integer")
        if not isinstance(dep, (list, tuple)):
            raise ValueError("dependencies must be a list")
        dur[jid] = d
        deps[jid] = list(dep)
        order.append(jid)

    idset = set(order)
    for jid in order:
        for dep_id in deps[jid]:
            if dep_id not in idset:
                raise ValueError("missing dependency id: %r for job %r" % (dep_id, jid))

    # Cycle detection (iterative) over the whole dependency graph.
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {jid: WHITE for jid in order}
    for start in order:
        if color[start] != WHITE:
            continue
        stack = [(start, iter(deps[start]))]
        color[start] = GRAY
        while stack:
            node, it = stack[-1]
            advanced = False
            for dep_id in it:
                if color[dep_id] == GRAY:
                    raise ValueError("circular dependency involving %r" % dep_id)
                if color[dep_id] == WHITE:
                    color[dep_id] = GRAY
                    stack.append((dep_id, iter(deps[dep_id])))
                    advanced = True
                    break
            if not advanced:
                color[node] = BLACK
                stack.pop()

    result = {}
    completed = set()
    pending = set(order)
    running = []  # list of [jid, end]
    time = 0

    def ready_ids():
        return sorted(
            jid for jid in pending
            if all(d in completed for d in deps[jid])
        )

    while pending or running:
        if not running:
            # Run nothing now; start whatever can start at the current time.
            ready = ready_ids()
            if not ready:
                raise ValueError("no ready job and no running job")
            for jid in ready[:slots]:
                end = time + dur[jid]
                running.append([jid, end])
                result[jid] = (time, end)
                pending.discard(jid)
            continue

        free = slots - len(running)
        if free > 0:
            for jid in ready_ids()[:free]:
                end = time + dur[jid]
                running.append([jid, end])
                result[jid] = (time, end)
                pending.discard(jid)

        next_end = min(end for _, end in running)
        time = next_end
        for jid, end in running:
            if end == time:
                completed.add(jid)
        running = [[jid, end] for jid, end in running if end > time]

    return result
