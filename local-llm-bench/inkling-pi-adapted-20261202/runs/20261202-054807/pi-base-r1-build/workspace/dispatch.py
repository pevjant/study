"""작업 스케줄러.

슬롯 개수에 맞게 의존 관계를 만족하는 작업들을 중단 없이 배치한다.
"""


def schedule(jobs, slots):
    """jobs를 slots개의 슬롯에 배치하여 {id: (시작, 종료)}를 반환한다.

    Args:
        jobs: (id, duration, dependencies) 튜플의 목록.
            id는 고유 문자열, duration은 양의 정수,
            dependencies는 선행 ID들의 목록.
        slots: 동시에 실행 가능한 작업의 수(양의 정수).

    Returns:
        각 작업 ID를 (시작 시각, 종료 시각) 정수 튜플에 대응시키는 dict.

    Raises:
        ValueError: slots가 1 미만이거나, 선행 ID가 없거나,
            작업 그래프에 순환이 있거나, 입력 형식이 올바르지 않을 때.
    """
    if not isinstance(slots, int) or slots < 1:
        raise ValueError("slots must be a positive integer")

    # ---- 입력 파싱 / 구조 검증 ----
    parsed = []
    seen = set()
    for entry in jobs:
        if not isinstance(entry, (list, tuple)) or len(entry) != 3:
            raise ValueError("each job must be a (id, duration, dependencies) tuple")
        job_id, duration, deps = entry
        if not isinstance(job_id, str):
            raise ValueError("job id must be a string")
        if not isinstance(duration, int) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if not isinstance(deps, (list, tuple)):
            raise ValueError("dependencies must be a list of job ids")
        dep_list = list(deps)
        if any(not isinstance(d, str) for d in dep_list):
            raise ValueError("dependencies must be job ids (strings)")
        if job_id in seen:
            raise ValueError("duplicate job id: %r" % job_id)
        seen.add(job_id)
        parsed.append((job_id, duration, dep_list))

    # ---- 선행 ID 존재 검증 ----
    for job_id, _, deps in parsed:
        for dep in deps:
            if dep not in seen:
                raise ValueError("unknown dependency id: %r" % dep)

    # ---- 순환 검증 (독립적인 정상 부분이 있어도 전체 그래프 기준) ----
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {job_id: WHITE for job_id, _, _ in parsed}
    deps_map = {job_id: deps for job_id, _, deps in parsed}
    for root, _, _ in parsed:
        if color[root] != WHITE:
            continue
        color[root] = GRAY
        stack = [(root, iter(deps_map[root]))]
        while stack:
            node, it = stack[-1]
            descended = False
            for dep in it:
                if color[dep] == WHITE:
                    color[dep] = GRAY
                    stack.append((dep, iter(deps_map[dep])))
                    descended = True
                    break
                if color[dep] == GRAY:
                    raise ValueError("dependency cycle detected")
            if not descended:
                color[node] = BLACK
                stack.pop()

    # ---- 시뮬레이션 ----
    durations = {job_id: duration for job_id, duration, _ in parsed}
    clock = 0
    result = {}
    finished = set()
    started = set()
    running = []  # [(job_id, end_time)]

    while len(finished) < len(parsed):
        # 현재 시각에 준비 완료된 작업들: 선행 작업이 모두 종료된 것 중 미시작 것
        ready = sorted(
            job_id for job_id, _, deps in parsed
            if job_id not in started and all(d in finished for d in deps)
        )
        free_slots = slots - len(running)
        while free_slots > 0 and ready:
            job_id = ready.pop(0)
            end = clock + durations[job_id]
            result[job_id] = (clock, end)
            started.add(job_id)
            running.append((job_id, end))
            free_slots -= 1

        if not running:
            if len(finished) == len(parsed):
                break
            raise ValueError("dependency deadlock")  # 검증 이후 도달 불가

        # 다음 종료 시각으로 진행. 해당 시각에 끝나는 작업은 전부 반영한다.
        next_end = min(end for _, end in running)
        still_running = []
        for job_id, end in running:
            if end == next_end:
                finished.add(job_id)
            else:
                still_running.append((job_id, end))
        running = still_running
        clock = next_end

    return result
