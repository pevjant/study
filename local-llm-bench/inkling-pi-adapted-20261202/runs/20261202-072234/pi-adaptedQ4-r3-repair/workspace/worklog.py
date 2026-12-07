from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    latest = {}
    for r in rows:
        rid = r['id']
        rev = r.get('revision', 0)
        if rid not in latest or rev > latest[rid].get('revision', 0):
            latest[rid] = r

    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)

    total = 0
    for r in latest.values():
        if r.get('deleted'):
            continue
        if r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if start <= started < end:
            total += r['seconds']

    return total // 60
