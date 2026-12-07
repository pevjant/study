from collections import deque

def schedule(jobs, slots):
    if not isinstance(slots, int) or isinstance(slots, bool) or slots < 1:
        raise ValueError("slots must be a positive integer")
    by_id = {}
    for job in jobs:
        jid, duration, deps = job
        if not isinstance(jid, str) or not jid:
            raise ValueError("job id must be a non-empty string")
        if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
            raise ValueError("duration must be a positive integer")
        if not isinstance(deps, list) or any(not isinstance(d, str) for d in deps):
            raise ValueError("dependencies must be a list of strings")
        if jid in by_id:
            raise ValueError(f"duplicate job id: {jid}")
        by_id[jid] = (duration, list(dict.fromkeys(deps)))
    for jid, (_, deps) in by_id.items():
        for d in deps:
            if d not in by_id:
                raise ValueError(f"missing dependency: {d}")
    remaining = {jid: list(deps) for jid, (_, deps) in by_id.items()}
    queue = deque([jid for jid, deps in remaining.items() if not deps])
    processed = 0
    while queue:
        jid = queue.popleft()
        processed += 1
        for other, deps in remaining.items():
            if jid in deps:
                deps.remove(jid)
                if not deps:
                    queue.append(other)
    if processed != len(by_id):
        raise ValueError("dependency cycle detected")
    completed = set()
    started = set()
    running = []
    result = {}
    t = 0
    while len(result) < len(by_id):
        still = []
        for jid, end in running:
            if end == t:
                completed.add(jid)
            else:
                still.append((jid, end))
        running = still
        ready = sorted(jid for jid in by_id if jid not in started and all(d in completed for d in by_id[jid][1]))
        for _ in range(slots - len(running)):
            if not ready:
                break
            jid = ready.pop(0)
            duration, _ = by_id[jid]
            result[jid] = (t, t + duration)
            started.add(jid)
            running.append((jid, t + duration))
        if running:
            t = min(end for _, end in running)
    return result
