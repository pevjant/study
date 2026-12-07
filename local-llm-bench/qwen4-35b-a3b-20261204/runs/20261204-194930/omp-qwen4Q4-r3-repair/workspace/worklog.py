from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    end = monday + timedelta(days=7)
    latest = {}
    for r in rows:
        cur = latest.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            latest[r['id']] = r
    total = 0
    for r in latest.values():
        if r['deleted'] or r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started']).astimezone(KST)
        if monday <= started.date() < end:
            total += r['seconds']
    return total // 60