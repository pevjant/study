from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    best = {}
    for r in rows:
        cur = best.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            best[r['id']] = r
    start = datetime.combine(monday, datetime.min.time(), tzinfo=KST)
    end = start + timedelta(days=7)
    total = 0
    for r in best.values():
        if r['who'] != person or r.get('deleted'):
            continue
        started = datetime.fromisoformat(r['started'])
        if started.tzinfo is None:
            started = started.replace(tzinfo=KST)
        if start <= started < end:
            total += r['seconds']
    return total // 60
