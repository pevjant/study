import heapq


def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")

    jobs = list(jobs)
    if not jobs:
        return {}

    ids = {j[0] for j in jobs}
    for j in jobs:
        for dep in j[2]:
            if dep not in ids:
                raise ValueError("unknown dependency: %r" % (dep,))

    dur = {j[0]: j[1] for j in jobs}
    deps = {j[0]: j[2] for j in jobs}

    dependents = {i: [] for i in ids}
    remaining = {}
    for i in ids:
        remaining[i] = len(deps[i])
        for dep in deps[i]:
            dependents[dep].append(i)

    ready = [i for i in ids if remaining[i] == 0]
    heapq.heapify(ready)
    running = []  # (end_time, id)
    available = slots
    time = 0
    result = {}
    total = len(jobs)

    while len(result) < total:
        # 반영: 지금 시각에 끝나는 작업을 전부 처리
        while running and running[0][0] <= time:
            _, rid = heapq.heappop(running)
            available += 1
            for child in dependents[rid]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    heapq.heappush(ready, child)
        # 시작: 빈 슬롯마다 준비된 작업 중 ID 사전순
        while ready and available > 0:
            rid = heapq.heappop(ready)
            start = time
            result[rid] = (start, start + dur[rid])
            available -= 1
            heapq.heappush(running, (start + dur[rid], rid))
        if running:
            time = running[0][0]
        else:
            raise ValueError("dependency cycle detected")

    return result