from datetime import datetime, timedelta, timezone, time as dtime

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    latest = {}
    for r in rows:
        rid = r['id']
        rev = r.get('revision', 0)
        cur = latest.get(rid)
        if cur is None or rev > cur[0]:
            latest[rid] = (rev, r)

    start = datetime.combine(monday, dtime(0, 0), tzinfo=KST)
    end = start + timedelta(days=7)

    total = 0
    for _, r in latest.values():
        if r.get('deleted'):
            continue
        if r.get('who') != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if started.tzinfo is None:
            started = started.replace(tzinfo=KST)
        started_kst = started.astimezone(KST)
        if start <= started_kst < end:
            total += r.get('seconds', 0)
    return total // 60
