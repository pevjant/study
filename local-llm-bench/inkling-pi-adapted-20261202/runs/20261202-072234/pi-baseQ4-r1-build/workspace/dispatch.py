from collections import deque


def schedule(jobs, slots):
    """
    jobs: list of (id, duration, dependencies)
        id: unique string
        duration: positive integer (in time units)
        dependencies: list of predecessor id strings
    slots: number of concurrent slots (>= 1)

    Returns {id: (start, end)} with integer times, starting from 0.
    Non-preemptive. At each time, all tasks ending at that time are
    reflected first, then every empty slot starts the currently ready
    task with the smallest id (lexicographic). No slot is left idle
    for future work.
    Raises ValueError on missing dependency, dependency cycle, or slots < 1.
    Does not modify the input.
    """
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be a positive integer (>= 1)")

    job_map = {}
    for job in jobs:
        try:
            jid, duration, deps = job
        except Exception as e:
            raise ValueError(
                "each job must be a (id, duration, dependencies) tuple"
            ) from e
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if isinstance(deps, str) or not isinstance(deps, (list, tuple)):
            raise ValueError("dependencies must be a list of job ids")
        if jid in job_map:
            raise ValueError("duplicate job id: %r" % jid)
        job_map[jid] = (duration, tuple(deps))

    for jid, (_, deps) in job_map.items():
        for dep in deps:
            if dep not in job_map:
                raise ValueError("missing dependency %r for job %r" % (dep, jid))

    # dependency cycle detection (Kahn's algorithm)
    children = {jid: [] for jid in job_map}
    in_degree = {jid: 0 for jid in job_map}
    for jid, (_, deps) in job_map.items():
        for dep in set(deps):
            children[dep].append(jid)
            in_degree[jid] += 1
    q = deque(jid for jid, d in in_degree.items() if d == 0)
    processed = 0
    while q:
        u = q.popleft()
        processed += 1
        for v in children[u]:
            in_degree[v] -= 1
            if in_degree[v] == 0:
                q.append(v)
    if processed != len(job_map):
        raise ValueError("dependency cycle detected")

    done = set()
    running = {}  # jid -> end time
    started = {}  # jid -> start time
    time = 0
    n = len(job_map)
    while len(done) < n:
        # reflect all tasks ending at this time
        for jid in [jid for jid, end in running.items() if end == time]:
            del running[jid]
            done.add(jid)
        # start, in id order, one task per empty slot
        ready = sorted(
            jid
            for jid, (_, deps) in job_map.items()
            if jid not in done
            and jid not in running
            and all(dep in done for dep in deps)
        )
        empty = slots - len(running)
        for jid in ready:
            if empty <= 0:
                break
            running[jid] = time + job_map[jid][0]
            started[jid] = time
            empty -= 1
        time += 1

    return {jid: (started[jid], started[jid] + job_map[jid][0]) for jid in job_map}
