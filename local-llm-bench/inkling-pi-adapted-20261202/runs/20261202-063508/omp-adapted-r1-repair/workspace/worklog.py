from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))

def minutes(rows, person, monday):
    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)
    latest = {}
    for r in rows:
        cur = latest.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            latest[r['id']] = r
    total = 0
    for r in latest.values():
        if r['who'] != person or r.get('deleted'):
            continue
        started = datetime.fromisoformat(r['started'])
        if started.tzinfo is None:
            started = started.replace(tzinfo=KST)
        s = started.astimezone(KST)
        if start <= s < end:
            total += r['seconds']
    return total // 60
