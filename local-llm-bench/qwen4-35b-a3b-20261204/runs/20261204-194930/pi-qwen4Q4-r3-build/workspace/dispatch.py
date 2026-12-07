"""Simple dependency-aware job scheduler.

schedule(jobs, slots) returns a dict mapping each job id to a
(start, end) pair of integer times.
"""

from collections import deque


def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be at least 1")

    # Normalize/validate input without mutating it.
    duration_of = {}
    deps_of = {}
    for job in jobs:
        jid, dur, deps = job[0], job[1], job[2]
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if not isinstance(dur, int) or isinstance(dur, bool) or dur < 1:
            raise ValueError("duration must be a positive integer")
        if jid in duration_of:
            raise ValueError("duplicate job id: %r" % (jid,))
        duration_of[jid] = dur
        deps_of[jid] = list(deps)
    for jid, deps in deps_of.items():
        for d in deps:
            if d not in duration_of:
                raise ValueError("missing dependency: %r" % (d,))

    # Kahn's algorithm for topological order; detects cycles.
    dependents = {jid: [] for jid in duration_of}
    remaining = {jid: len(deps_of[jid]) for jid in duration_of}
    queue = deque(jid for jid in sorted(duration_of) if remaining[jid] == 0)
    order = []
    while queue:
        jid = queue.popleft()
        order.append(jid)
        for other in duration_of:
            if jid in deps_of[other]:
                remaining[other] -= 1
                if remaining[other] == 0:
                    queue.append(other)
    if len(order) != len(duration_of):
        raise ValueError("dependency cycle detected")

    # Ready set: jobs whose dependencies are all scheduled, ordered by id.
    import heapq
    ready = [jid for jid in duration_of if not deps_of[jid]]
    heapq.heapify(ready)
    scheduled_at = {}
    done = set()
    time = 0
    while ready:
        # Start every ready job (id order) at the current time.
        batch = sorted(ready)
        ready = []
        for jid in batch:
            scheduled_at[jid] = (time, time + duration_of[jid])
            done.add(jid)
        time = max(end for _, end in scheduled_at.values())
        # Release jobs whose dependencies all finish by `time`.
        for jid in order:
            if jid in done:
                continue
            if all(d in done for d in deps_of[jid]):
                ready.append(jid)
        heapq.heapify(ready)

    return scheduled_at
