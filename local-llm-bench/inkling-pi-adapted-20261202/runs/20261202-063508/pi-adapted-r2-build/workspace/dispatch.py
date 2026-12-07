def schedule(jobs, slots):
    """Assign each job an (start, end) integer time.

    jobs: list of (id, duration, dependencies) tuples.
    slots: number of concurrent jobs.
    Returns dict {id: (start, end)}. Does not mutate input.
    """
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError('slots must be a positive integer')

    jobs = list(jobs)
    dur = {}
    deps = {}
    for item in jobs:
        job_id, duration, dependencies = item
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError('duration must be a positive integer')
        if job_id in dur:
            raise ValueError('job ids must be unique')
        dependencies = list(dependencies)
        dur[job_id] = duration
        deps[job_id] = dependencies

    all_ids = set(dur)
    for job_id, ds in deps.items():
        for d in ds:
            if d not in all_ids:
                raise ValueError('missing dependency: %s (for job %s)' % (d, job_id))

    # cycle check (Kahn's algorithm)
    indegree = {job_id: len(set(ds)) for job_id, ds in deps.items()}
    dependents = {job_id: [] for job_id in dur}
    for job_id, ds in deps.items():
        for d in set(ds):
            dependents[d].append(job_id)
    queue = [job_id for job_id in dur if indegree[job_id] == 0]
    processed = 0
    while queue:
        node = queue.pop()
        processed += 1
        for m in dependents[node]:
            indegree[m] -= 1
            if indegree[m] == 0:
                queue.append(m)
    if processed < len(dur):
        raise ValueError('dependency cycle detected')

    completed = set()
    running = {}   # job_id -> end time
    started = {}   # job_id -> start time
    result = {}
    t = 0
    remaining = len(dur)

    while remaining > 0:
        while len(running) < slots:
            ready = [
                job_id for job_id in dur
                if job_id not in completed
                and job_id not in running
                and all(d in completed for d in deps[job_id])
            ]
            if not ready:
                break
            pick = min(ready)
            running[pick] = t + dur[pick]
            started[pick] = t
        if not running:
            raise ValueError('dependency cycle detected')  # unreachable after Kahn
        t = min(running.values())
        for job_id in [i for i, e in running.items() if e == t]:
            result[job_id] = (started[job_id], t)
            completed.add(job_id)
            del running[job_id]
            remaining -= 1

    return result
