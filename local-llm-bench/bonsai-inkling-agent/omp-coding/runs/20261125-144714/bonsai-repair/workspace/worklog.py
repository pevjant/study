from datetime import datetime, timedelta, timezone

_KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    best = {}
    for r in rows:
        cur = best.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            best[r['id']] = r
    end = monday + timedelta(days=7)
    total = 0
    for r in best.values():
        if r['deleted'] or r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started']).astimezone(_KST)
        if monday <= started.date() < end:
            total += r['seconds']
    return total // 60
