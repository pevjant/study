"""Simple integer-time job scheduler.

schedule(jobs, slots) maps each job id to (start, end).
Jobs are tuples of (id, duration, dependencies).
"""


def schedule(jobs, slots):
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be a positive integer")

    if not isinstance(jobs, (list, tuple)):
        raise ValueError("jobs must be a list of (id, duration, dependencies)")

    ids = set()
    durations = {}
    deps = {}
    for job in jobs:
        try:
            jid, duration, dependencies = job
        except Exception:
            raise ValueError("each job must be a (id, duration, dependencies) triple")
        if not isinstance(jid, str) or not jid:
            raise ValueError("job id must be a non-empty string")
        if jid in ids:
            raise ValueError("duplicate job id: %r" % jid)
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError("duration must be a positive integer for job %r" % jid)
        if not isinstance(dependencies, (list, tuple)):
            raise ValueError("dependencies must be a list of ids for job %r" % jid)
        dlist = list(dict.fromkeys(dependencies))  # dedupe, keep order
        for d in dlist:
            if not isinstance(d, str):
                raise ValueError("dependency ids must be strings for job %r" % jid)
        ids.add(jid)
        durations[jid] = duration
        deps[jid] = dlist

    # missing dependency check
    for jid, dlist in deps.items():
        for d in dlist:
            if d not in ids:
                raise ValueError("job %r has missing dependency %r" % (jid, d))

    # cycle detection (any cycle anywhere, even with independent acyclic parts)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {jid: WHITE for jid in ids}
    for start in ids:
        if color[start] != WHITE:
            continue
        color[start] = GRAY
        stack = [(start, 0)]
        while stack:
            node, idx = stack[-1]
            if idx < len(deps[node]):
                d = deps[node][idx]
                stack[-1] = (node, idx + 1)
                if color[d] == GRAY:
                    raise ValueError("dependency cycle detected")
                if color[d] == WHITE:
                    color[d] = GRAY
                    stack.append((d, 0))
            else:
                color[node] = BLACK
                stack.pop()

    # build reverse mapping: dependents of each job
    dependents = {jid: [] for jid in ids}
    for jid, dlist in deps.items():
        for d in dlist:
            dependents[d].append(jid)

    remaining = {jid: len(deps[jid]) for jid in ids}
    ready = set(jid for jid in ids if not deps[jid])
    result = {}
    running = {}          # jid -> end time
    to_start = set(ids)
    t = 0

    while to_start:
        # apply all jobs ending at time t first
        finished = [jid for jid, end in list(running.items()) if end == t]
        for jid in finished:
            del running[jid]
            for other in dependents[jid]:
                remaining[other] -= 1
                if remaining[other] == 0:
                    ready.add(other)

        empty_slots = slots - len(running)
        for _ in range(empty_slots):
            if not ready:
                break
            jid = min(ready)
            ready.remove(jid)
            start = t
            end = t + durations[jid]
            result[jid] = (start, end)
            running[jid] = end
            to_start.discard(jid)

        t += 1

    return result
