def schedule(jobs, slots):
    """Schedule jobs into integer time slots.

    jobs: list of (id, duration, dependencies) tuples.
    slots: number of concurrent slots (>= 1).

    Returns dict mapping job id -> (start, end) integer times.
    """
    if slots < 1:
        raise ValueError("slots must be >= 1")

    info = {}
    for item in jobs:
        jid, duration, deps = item
        info[jid] = {"duration": duration, "deps": list(deps)}

    # Missing predecessor check
    for jid, d in info.items():
        for dep in d["deps"]:
            if dep not in info:
                raise ValueError(f"missing dependency: {dep}")

    # Cycle check (any cycle, even with independent normal parts)
    done = set()
    pending = set(info)
    while pending:
        ready_topo = {j for j in pending if all(dep in done for dep in info[j]["deps"])}
        if not ready_topo:
            raise ValueError("cycle detected")
        done.update(ready_topo)
        pending -= ready_topo

    result = {}
    running = {}      # job id -> end time
    finished = set()
    never_started = set(info)
    t = 0

    while never_started:
        # 1) 반영: 이 시각에 끝나는 작업 전부 완료 처리
        finished_now = [j for j, e in running.items() if e == t]
        for j in finished_now:
            del running[j]
            finished.add(j)

        # 2) 지금 준비된 작업 (선행 조건 모두 완료, 아직 시작 안 함)
        ready = sorted(j for j in never_started if all(d in finished for d in info[j]["deps"]))

        # 3) 빈 슬롯마다 ID 사전순으로 시작 (미래를 위해 슬롯 비우지 않음)
        empty = slots - len(running)
        for j in ready:
            if empty <= 0:
                break
            t_end = t + info[j]["duration"]
            result[j] = (t, t_end)
            running[j] = t_end
            never_started.discard(j)
            empty -= 1

        # 4) 다음 이벤트 시각으로 진행
        if not running:
            if not never_started:
                break
            # 실행 중인 작업이 없는데 남은 작업이 있으면 도달 불가능(검증으로 배제됨)
            raise ValueError("cycle detected")
        next_time = min(running.values())
        if next_time <= t:
            raise ValueError("cycle detected")
        t = next_time

    return result
