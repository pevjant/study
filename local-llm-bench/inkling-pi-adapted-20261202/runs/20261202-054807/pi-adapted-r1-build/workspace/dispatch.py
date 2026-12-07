from collections import deque


def schedule(jobs, slots):
    if not isinstance(slots, int) or slots < 1:
        raise ValueError("slots must be an integer >= 1")

    entries = {}
    for item in jobs:
        if not isinstance(item, (tuple, list)) or len(item) != 3:
            raise ValueError("each job must be a (id, duration, dependencies) tuple")
        jid, duration, deps = item
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if jid in entries:
            raise ValueError("job id must be unique")
        if not isinstance(duration, int) or duration <= 0:
            raise ValueError("duration must be a positive integer")
        if not isinstance(deps, (list, tuple)):
            raise ValueError("dependencies must be a list of job ids")
        dep_set = set()
        for d in deps:
            if not isinstance(d, str):
                raise ValueError("dependencies must be job ids (strings)")
            dep_set.add(d)
        entries[jid] = (duration, dep_set)

    for jid, (_, dep_set) in entries.items():
        for d in dep_set:
            if d not in entries:
                raise ValueError("unknown dependency: %s" % d)

    # Cycle detection via Kahn's algorithm
    indegree = {jid: len(dep_set) for jid, (_, dep_set) in entries.items()}
    q = deque(jid for jid, deg in indegree.items() if deg == 0)
    visited = 0
    while q:
        jid = q.popleft()
        visited += 1
        for other, (_, dep_set) in entries.items():
            if jid in dep_set:
                indegree[other] -= 1
                if indegree[other] == 0:
                    q.append(other)
    if visited != len(entries):
        raise ValueError("dependency cycle detected")

    n = len(entries)
    done = set()
    running = {}  # jid -> (start, end)
    result = {}
    t = 0
    while len(result) < n:
        # Reflect all jobs ending at this time
        for jid in [jid for jid, (s, e) in running.items() if e == t]:
            result[jid] = running[jid]
            done.add(jid)
            del running[jid]

        ready = sorted(
            jid
            for jid, (_, dep_set) in entries.items()
            if jid not in done and jid not in running and dep_set <= done
        )
        available = slots - len(running)
        for jid in ready[:available]:
            duration = entries[jid][0]
            running[jid] = (t, t + duration)

        if not running:
            break
        t = min(e for _, e in running.values())

    return result
