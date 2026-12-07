def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")

    ids = []
    id_set = set()
    duration = {}
    deps_map = {}
    for item in jobs:
        job_id, dur, deps = item
        if not isinstance(job_id, str) or not job_id:
            raise ValueError("job id must be a non-empty string")
        if job_id in id_set:
            raise ValueError(f"duplicate job id: {job_id}")
        if not isinstance(dur, int) or isinstance(dur, bool) or dur < 1:
            raise ValueError(f"duration must be a positive integer: {dur!r}")
        if deps is None:
            deps = []
        duration[job_id] = dur
        deps_map[job_id] = set()
        id_set.add(job_id)
        ids.append(job_id)

    for job_id, deps in zip(ids, (item[2] for item in jobs)):
        for dep in deps:
            if not isinstance(dep, str) or dep not in id_set:
                raise ValueError(f"missing dependency: {dep!r} for {job_id!r}")
            deps_map[job_id].add(dep)

    # cycle detection (Kahn)
    in_degree = {job_id: len(deps_map[job_id]) for job_id in ids}
    from collections import deque
    queue = deque(job_id for job_id in ids if in_degree[job_id] == 0)
    processed = 0
    dep_users = {job_id: [] for job_id in ids}
    for job_id, deps in deps_map.items():
        for dep in deps:
            dep_users[dep].append(job_id)
    while queue:
        job_id = queue.popleft()
        processed += 1
        for user in dep_users[job_id]:
            in_degree[user] -= 1
            if in_degree[user] == 0:
                queue.append(user)
    if processed < len(ids):
        raise ValueError("dependency cycle detected")

    remaining = {job_id: set(deps) for job_id, deps in deps_map.items()}
    duration = {job_id: item[1] for job_id, item in zip(ids, jobs)}
    result = {}
    running = []  # list of (id, end_time)
    started = set()
    t = 0
    total = len(ids)

    while len(result) < total:
        free = slots - len(running)
        if free > 0:
            prepared = sorted(
                job_id for job_id in ids
                if job_id not in started and not remaining[job_id]
            )
            for job_id in prepared[:free]:
                result[job_id] = (t, t + duration[job_id])
                running.append((job_id, t + duration[job_id]))
                started.add(job_id)

        if not running:
            # DAG validated above; nothing to schedule but result incomplete
            raise ValueError("unable to schedule remaining jobs")

        next_end = min(end for _, end in running)
        t = next_end
        still_running = []
        for job_id, end in running:
            if end == t:
                for other in remaining:
                    remaining[other].discard(job_id)
            else:
                still_running.append((job_id, end))
        running = still_running

    return result
