def schedule(jobs, slots):
    if isinstance(slots, bool) or not isinstance(slots, int) or slots < 1:
        raise ValueError("slots must be an integer >= 1")

    durations = {}
    deps = {}
    for job in jobs:
        try:
            job_id, duration, job_deps = job
        except Exception:
            raise ValueError("each job must be a (id, duration, dependencies) tuple")
        if not isinstance(job_id, str):
            raise ValueError("job id must be a string")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if not isinstance(job_deps, (list, tuple)) or not all(isinstance(d, str) for d in job_deps):
            raise ValueError("dependencies must be a list of id strings")
        if job_id in durations:
            raise ValueError("duplicate job id: %r" % job_id)
        durations[job_id] = duration
        deps[job_id] = set(job_deps)

    missing = {d for ds in deps.values() for d in ds} - set(durations)
    if missing:
        raise ValueError("missing dependency ids: %s" % sorted(missing))

    remaining = {i: set(ds) for i, ds in deps.items()}
    indegree = {i: len(remaining[i]) for i in durations}
    stack = [i for i in durations if indegree[i] == 0]
    processed = 0
    while stack:
        i = stack.pop()
        processed += 1
        for j in list(remaining):
            if i in remaining[j]:
                remaining[j].discard(i)
                indegree[j] -= 1
                if indegree[j] == 0:
                    stack.append(j)
    if processed != len(durations):
        raise ValueError("dependency cycle detected")

    pending = set(durations)
    running = {}
    done = set()
    result = {}
    time = 0
    while pending or running:
        if not running and not pending:
            break
        empty = slots - len(running)
        if empty > 0:
            ready = sorted(i for i in pending if deps[i] <= done)
            for i in ready[:empty]:
                running[i] = time + durations[i]
                pending.discard(i)
        if not running:
            raise ValueError("dependency cycle detected")
        next_time = min(running.values())
        for i in [i for i, e in running.items() if e == next_time]:
            running.pop(i)
            result[i] = (next_time - durations[i], next_time)
            done.add(i)
        time = next_time

    return result
