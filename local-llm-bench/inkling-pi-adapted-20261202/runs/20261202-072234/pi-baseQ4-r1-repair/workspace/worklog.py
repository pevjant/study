from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    if isinstance(monday, datetime):
        monday = monday.date()

    latest = {}
    for r in rows:
        rid = r['id']
        cur = latest.get(rid)
        if cur is None or r['revision'] > cur['revision']:
            latest[rid] = r

    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)

    total = 0
    for r in latest.values():
        if r.get('deleted'):
            continue
        if r['who'] != person:
            continue
        dt = datetime.fromisoformat(r['started'])
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KST)
        dt = dt.astimezone(KST)
        if start <= dt < end:
            total += r['seconds']
    return total // 60
