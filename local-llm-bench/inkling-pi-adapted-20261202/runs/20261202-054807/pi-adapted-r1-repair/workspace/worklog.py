from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    best = {}
    for r in rows:
        rid = r['id']
        rev = r.get('revision', 0)
        if rid not in best or rev > best[rid].get('revision', 0):
            best[rid] = r
    start = datetime(monday.year, monday.month, monday.day, 0, 0, 0, tzinfo=KST)
    end = start + timedelta(days=7)
    total = 0
    for r in best.values():
        if r.get('deleted'):
            continue
        if r.get('who') != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if started.tzinfo is None:
            started = started.replace(tzinfo=KST)
        if start <= started.astimezone(KST) < end:
            total += r['seconds']
    return total // 60
