from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    start = datetime.combine(monday, datetime.min.time(), KST)
    end = start + timedelta(days=7)
    latest = {}
    for r in rows:
        cur = latest.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            latest[r['id']] = r
    total = 0
    for r in latest.values():
        if r['deleted'] or r['who'] != person:
            continue
        t = datetime.fromisoformat(r['started'])
        if start <= t < end:
            total += r['seconds']
    return total // 60
