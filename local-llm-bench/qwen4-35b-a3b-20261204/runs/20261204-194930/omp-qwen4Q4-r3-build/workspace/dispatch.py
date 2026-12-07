"""Slot-based non-preemptive scheduler. Standard library only."""

import heapq


def schedule(jobs, slots):
    """Map each job id to an integer (start, end) time.

    jobs: list of (id, duration, dependencies). At every time point, jobs
    finishing at that time are applied first, then each empty slot starts the
    alphabetically smallest ready job. Runs start at time 0; a job never
    pauses. Raises ValueError on missing dependencies, a cycle, or slots < 1.
    """
    if slots < 1:
        raise ValueError("slots must be >= 1")

    ids = [jid for jid, _, _ in jobs]
    known = set(ids)
    duration = {}
    dependents = {jid: [] for jid in ids}
    for jid, d, ds in jobs:
        duration[jid] = d
        for dep in ds:
            if dep not in known:
                raise ValueError("unknown dependency %r of job %r" % (dep, jid))
            dependents[dep].append(jid)

    # Kahn's algorithm on a copy; leftover nodes mean a cycle exists,
    # even when other jobs form an independent acyclic part.
    deg = {jid: len(ds) for jid, _, ds in jobs}
    queue = [jid for jid in ids if deg[jid] == 0]
    heapq.heapify(queue)
    seen = 0
    while queue:
        jid = heapq.heappop(queue)
        seen += 1
        for nxt in dependents[jid]:
            deg[nxt] -= 1
            if deg[nxt] == 0:
                heapq.heappush(queue, nxt)
    if seen != len(ids):
        raise ValueError("dependency cycle")

    indeg = {jid: len(ds) for jid, _, ds in jobs}
    ready = [jid for jid in ids if indeg[jid] == 0]
    heapq.heapify(ready)
    free_at = [0] * slots  # time each slot becomes free
    pending = []           # (finish_time, jid) of running jobs
    result = {}
    remaining = len(ids)
    now = 0
    while remaining:
        while pending and pending[0][0] == now:  # apply all finishes at `now`
            _, done = heapq.heappop(pending)
            for nxt in dependents[done]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    heapq.heappush(ready, nxt)
        for i in range(slots):  # fill every empty slot, smallest id first
            if free_at[i] <= now and ready:
                jid = heapq.heappop(ready)
                end = now + duration[jid]
                result[jid] = (now, end)
                free_at[i] = end
                heapq.heappush(pending, (end, jid))
                remaining -= 1
        if remaining == 0:
            break
        now = pending[0][0]  # next finish event; strictly increasing
    return result
