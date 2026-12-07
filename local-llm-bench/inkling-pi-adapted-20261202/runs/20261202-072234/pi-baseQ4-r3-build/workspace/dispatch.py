def schedule(jobs, slots):
    """각 작업 ID를 (시작, 종료) 정수 시각에 대응시키는 dict를 반환한다.

    jobs: (id, duration, dependencies) 튜플의 목록.
    """
    if slots < 1:
        raise ValueError("slots must be >= 1")

    durations = {}
    deps = {}
    for item in jobs:
        job_id, duration, dependencies = item
        if not isinstance(job_id, str):
            raise ValueError("job id must be a string")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if job_id in durations:
            raise ValueError(f"duplicate job id: {job_id!r}")
        dep_set = set()
        for d in dependencies:
            if not isinstance(d, str):
                raise ValueError("dependency id must be a string")
            dep_set.add(d)
        durations[job_id] = duration
        deps[job_id] = dep_set

    for job_id, ds in deps.items():
        for d in ds:
            if d not in durations:
                raise ValueError(f"missing prerequisite id: {d!r} (for job {job_id!r})")

    # 순환 검사 (3색 DFS, 반복적으로 수행)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {i: WHITE for i in durations}
    dep_lists = {i: sorted(ds) for i, ds in deps.items()}
    for start in list(durations):
        if color[start] != WHITE:
            continue
        color[start] = GRAY
        stack = [start]
        idx_map = {start: 0}
        while stack:
            u = stack[-1]
            lst = dep_lists[u]
            i = idx_map[u]
            if i < len(lst):
                idx_map[u] = i + 1
                v = lst[i]
                if color[v] == GRAY:
                    raise ValueError("dependency cycle detected")
                if color[v] == WHITE:
                    color[v] = GRAY
                    idx_map[v] = 0
                    stack.append(v)
            else:
                color[u] = BLACK
                stack.pop()

    # 의존 관계 역참조 (dependents)
    dependents = {i: [] for i in durations}
    for i, ds in deps.items():
        for d in ds:
            dependents[d].append(i)

    running = {}       # id -> 종료 시각
    pending = set(durations)
    remaining = {i: set(ds) for i, ds in deps.items()}
    result = {}
    t = 0
    total = len(durations)

    while len(result) < total:
        # 이 시각에 끝나는 작업을 전부 반영
        for id_, end in list(running.items()):
            if end == t:
                del running[id_]
                for dependent in dependents[id_]:
                    remaining[dependent].discard(id_)
        # 빈 슬롯마다 지금 준비된 작업 중 ID 사전순으로 시작
        free = slots - len(running)
        while free > 0:
            ready = [i for i in pending if not remaining[i]]
            if not ready:
                break
            job_id = min(ready)
            pending.discard(job_id)
            dur = durations[job_id]
            result[job_id] = (t, t + dur)
            running[job_id] = t + dur
            free -= 1
        if not running and not pending:
            break
        next_times = list(running.values())
        if not next_times:
            break
        t = min(next_times)

    return result
