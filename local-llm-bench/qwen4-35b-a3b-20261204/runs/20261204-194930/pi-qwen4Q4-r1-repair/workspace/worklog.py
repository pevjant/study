from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)

    latest = {}
    for r in rows:
        rid = r['id']
        if rid not in latest or r['revision'] > latest[rid]['revision']:
            latest[rid] = r

    total = 0
    for r in latest.values():
        if r['deleted']:
            continue
        if r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started']).astimezone(KST)
        if start <= started < end:
            total += r['seconds']

    return total // 60
