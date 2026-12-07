from datetime import datetime, timedelta, time, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    latest = {}
    for r in rows:
        cur = latest.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            latest[r['id']] = r
    start = datetime.combine(monday, time.min, tzinfo=KST)
    end = start + timedelta(days=7)
    total = 0
    for r in latest.values():
        if r.get('deleted') or r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if start <= started < end:
            total += r['seconds']
    return total // 60
