from datetime import datetime, date, time, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    if isinstance(monday, datetime):
        monday = monday.date()
    start = datetime.combine(monday, time.min, tzinfo=KST)
    end = start + timedelta(days=7)

    latest = {}
    for r in rows:
        rid = r['id']
        rev = r.get('revision', 0)
        cur = latest.get(rid)
        if cur is None or rev > cur.get('revision', 0):
            latest[rid] = r

    total = 0
    for r in latest.values():
        if r.get('deleted'):
            continue
        if r.get('who') != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if started.tzinfo is None:
            started = started.replace(tzinfo=KST)
        if start <= started < end:
            total += r.get('seconds', 0)
    return total // 60
