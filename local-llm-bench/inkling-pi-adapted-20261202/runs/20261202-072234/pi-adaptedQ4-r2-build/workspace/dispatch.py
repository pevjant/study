"""작업 스케줄러."""
from collections import deque


def schedule(jobs, slots):
    """각 작업 ID를 (시작, 종료) 정수 시각에 대응시키는 dict를 반환한다.

    jobs: (id, duration, dependencies) 튜플 목록. id는 고유 문자열,
          duration은 양의 정수, dependencies는 선행 ID들의 목록.
    slots: 동시 실행 슬롯 수(>= 1).

    Raises:
        ValueError: 선행 ID 누락, 순환 의존, slots < 1인 경우.
    """
    if slots < 1:
        raise ValueError('slots must be at least 1')

    by_id = {}
    for jid, duration, deps in jobs:
        if jid in by_id:
            raise ValueError(f'duplicate job id: {jid!r}')
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError('duration must be a positive integer')
        by_id[jid] = (duration, list(deps))

    ids = set(by_id)
    for jid, (_, deps) in by_id.items():
        for d in deps:
            if d not in ids:
                raise ValueError(f'missing dependency {d!r} for job {jid!r}')

    # 순환 검사 (정상적인 독립 부분이 있어도 전역적으로 검사)
    in_deg = {jid: len(set(deps)) for jid, (_, deps) in by_id.items()}
    children = {d: [] for d in ids}
    for jid, (_, deps) in by_id.items():
        for d in set(deps):
            children[d].append(jid)
    queue = deque(jid for jid, deg in in_deg.items() if deg == 0)
    processed = 0
    while queue:
        jid = queue.popleft()
        processed += 1
        for child in children[jid]:
            in_deg[child] -= 1
            if in_deg[child] == 0:
                queue.append(child)
    if processed != len(by_id):
        raise ValueError('dependency cycle detected')

    if not by_id:
        return {}

    intervals = {}
    finished = {}   # jid -> 종료 시각
    running = []    # [(jid, 종료 시각), ...]
    pending = set(by_id)
    time = 0

    while pending or running:
        # 이 시각에 끝나는 작업을 전부 반영
        still_running = []
        for jid, end in running:
            if end <= time:
                finished[jid] = end
            else:
                still_running.append((jid, end))
        running = still_running

        free = slots - len(running)
        ready = sorted(
            jid for jid in pending
            if all(d in finished for d in by_id[jid][1])
        )
        for jid in ready[:free]:
            duration, _ = by_id[jid]
            pending.discard(jid)
            intervals[jid] = (time, time + duration)
            running.append((jid, time + duration))

        if not pending and not running:
            break
        if running:
            time = min(end for _, end in running)
        else:
            # 검증으로 인해 발생할 수 없는 상태
            raise ValueError('unable to schedule remaining jobs')

    return intervals
