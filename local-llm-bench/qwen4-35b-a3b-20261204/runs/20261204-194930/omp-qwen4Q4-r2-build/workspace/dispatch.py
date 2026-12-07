"""Greedy slot scheduler: schedule(jobs, slots) -> {job_id: (start, end)}."""

import heapq
from collections import defaultdict


def schedule(jobs, slots):
    if slots < 1:
        raise ValueError("slots must be >= 1")

    duration = {job_id: dur for job_id, dur, _ in jobs}
    deps = {job_id: set(dep_ids) for job_id, _, dep_ids in jobs}
    for job_id, dep_set in deps.items():
        for dep in dep_set:
            if dep not in duration:
                raise ValueError(f"unknown dependency {dep!r} for job {job_id!r}")

    children = defaultdict(list)
    pending = {}
    for job_id, dep_set in deps.items():
        pending[job_id] = len(dep_set)
        for dep in dep_set:
            children[dep].append(job_id)

    ready = [job_id for job_id in duration if pending[job_id] == 0]
    heapq.heapify(ready)
    running = []  # heap of (end_time, job_id) for in-flight jobs
    result = {}
    done = 0
    total = len(duration)
    now = 0

    while done < total:
        # reflect every completion at `now` before starting anything new
        while running and running[0][0] <= now:
            _, finished = heapq.heappop(running)
            done += 1
            for child in children[finished]:
                pending[child] -= 1
                if pending[child] == 0:
                    heapq.heappush(ready, child)
        free = slots - len(running)
        if ready and free > 0:
            while free > 0 and ready:
                job_id = heapq.heappop(ready)
                heapq.heappush(running, (now + duration[job_id], job_id))
                result[job_id] = (now, now + duration[job_id])
                free -= 1
        else:
            if not running:
                if done < total:
                    raise ValueError("dependency cycle detected")
                break
            now = running[0][0]

    return result