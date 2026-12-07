from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    best = {}
    for r in rows:
        rid = r['id']
        rev = r.get('revision', 0)
        if rid not in best or rev > best[rid].get('revision', 0):
            best[rid] = r

    start = datetime.combine(monday, datetime.min.time(), tzinfo=KST)
    end = start + timedelta(days=7)

    total = 0
    for r in best.values():
        if r.get('deleted'):
            continue
        if r.get('who') != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if start <= started < end:
            total += r.get('seconds', 0)
    return total // 60
