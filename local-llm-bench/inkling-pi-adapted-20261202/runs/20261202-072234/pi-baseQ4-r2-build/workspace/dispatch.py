"""비선점형 작업 디스패처."""


def schedule(jobs, slots):
    if isinstance(slots, bool) or not isinstance(slots, int) or slots < 1:
        raise ValueError("slots must be a positive integer")

    job_map = {}
    for item in jobs:
        try:
            jid, duration, dependencies = item
        except Exception as exc:
            raise ValueError("each job must be (id, duration, dependencies)") from exc
        if not isinstance(jid, str):
            raise ValueError("job id must be a string")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if isinstance(dependencies, (str, bytes)) or not isinstance(dependencies, (list, tuple)):
            raise ValueError("dependencies must be a list of job ids")
        if jid in job_map:
            raise ValueError(f"duplicate job id: {jid!r}")
        job_map[jid] = (duration, set(dependencies))

    for jid, (_, deps) in job_map.items():
        for d in deps:
            if d not in job_map:
                raise ValueError(f"missing dependency {d!r} for job {jid!r}")

    # Kahn의 알고리즘으로 순환 검사
    dependents = {jid: [] for jid in job_map}
    in_degree = {}
    for jid, (_, deps) in job_map.items():
        in_degree[jid] = len(deps)
        for d in deps:
            dependents[d].append(jid)
    queue = [jid for jid, deg in in_degree.items() if deg == 0]
    processed = 0
    while queue:
        u = queue.pop()
        processed += 1
        for v in dependents[u]:
            in_degree[v] -= 1
            if in_degree[v] == 0:
                queue.append(v)
    if processed < len(job_map):
        raise ValueError("dependency cycle detected")

    duration_of = {jid: dur for jid, (dur, _) in job_map.items()}
    remaining_deps = {jid: set(deps) for jid, (_, deps) in job_map.items()}
    started = {}
    active = []  # [jid, end]
    result = {}
    total = len(job_map)
    t = 0

    while len(result) < total:
        # 1) 이 시각에 끝나는 작업을 모두 완료 처리
        still_active = []
        for jid, end in active:
            if end == t:
                result[jid] = (started[jid], end)
                for v in dependents[jid]:
                    remaining_deps[v].discard(jid)
            else:
                still_active.append((jid, end))
        active = still_active

        # 2) 빈 슬롯마다 지금 준비된 작업 중 ID 사전순 첫 번째를 시작
        free = slots - len(active)
        while free > 0:
            ready = sorted(
                jid for jid in job_map
                if jid not in started and not remaining_deps[jid]
            )
            if not ready:
                break
            jid = ready[0]
            started[jid] = t
            active.append((jid, t + duration_of[jid]))
            free -= 1

        t += 1

    return result
