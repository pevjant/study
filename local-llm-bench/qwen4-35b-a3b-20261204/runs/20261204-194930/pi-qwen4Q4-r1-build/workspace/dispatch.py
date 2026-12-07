"""Event-driven non-preemptive scheduler (standard library only).

schedule(jobs, slots) returns a dict mapping each job id to an integer
(start, end) time pair.  Jobs start from time 0 and are never preempted.
Whenever jobs finish, all completions at the same instant are applied first,
then every free slot is filled with ready jobs in lexicographic id order.
Slots are never held idle for jobs that are not ready yet.

Raises ValueError on: a missing dependency id, a dependency cycle (even when
an independent acyclic part exists), slots < 1, or a non-positive / non-integer
duration.  The input is never mutated.
"""

import heapq


def schedule(jobs, slots):
    if isinstance(slots, bool) or not isinstance(slots, int) or slots < 1:
        raise ValueError("slots must be an integer >= 1")

    duration_of = {}
    deps_of = {}
    for entry in jobs:
        jid, duration, deps = entry
        if jid in duration_of:
            raise ValueError(f"duplicate job id {jid!r}")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
            raise ValueError(f"duration for job {jid!r} must be a positive integer")
        duration_of[jid] = duration
        deps_of[jid] = set(deps)

    for jid, deps in deps_of.items():
        for dep in deps:
            if dep not in duration_of:
                raise ValueError(f"job {jid!r} depends on missing job {dep!r}")

    # Cycle detection over the whole graph: an independent acyclic part does
    # not excuse a cycle elsewhere.
    indegree = {jid: 0 for jid in deps_of}
    children = {jid: [] for jid in deps_of}
    for jid, deps in deps_of.items():
        indegree[jid] = len(deps)
        for dep in deps:
            children[dep].append(jid)
    queue = sorted(jid for jid, d in indegree.items() if d == 0)
    resolved = 0
    while queue:
        jid = queue.pop(0)
        resolved += 1
        for child in children[jid]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if resolved != len(duration_of):
        raise ValueError("dependency cycle detected")

    # Simulation.
    result = {}
    remaining_deps = {jid: set(deps) for jid, deps in deps_of.items()}
    unfinished = set(deps_of)
    ready = sorted(jid for jid, deps in remaining_deps.items() if not deps)
    running = []  # heap of (end_time, jid)
    now = 0

    while unfinished:
        # 1) Apply every completion that happens exactly at `now` first.
        finished_now = [(end, jid) for end, jid in running if end == now]
        if finished_now:
            running = [(end, jid) for end, jid in running if end > now]
            heapq.heapify(running)
            for _, jid in finished_now:
                unfinished.discard(jid)
                for child in children[jid]:
                    deps = remaining_deps[child]
                    if child in unfinished and jid in deps:
                        deps.discard(jid)
                        if not deps:
                            ready.append(child)
            ready.sort()

        # 2) Fill every free slot with ready jobs, smallest id first.
        while ready and len(running) < slots:
            jid = ready.pop(0)
            end = now + duration_of[jid]
            result[jid] = (now, end)
            heapq.heappush(running, (end, jid))

        # 3) Advance to the next completion event (never idle a slot for a
        #    job that is not ready yet).
        if not running:
            if unfinished:
                raise ValueError("unresolvable scheduling state")
            break  # everything finished
        now = running[0][0]

    return result
