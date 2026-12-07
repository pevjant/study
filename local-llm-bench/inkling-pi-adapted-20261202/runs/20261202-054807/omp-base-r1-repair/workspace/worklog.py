from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9), 'KST')


def minutes(rows, person, monday):
    best = {}
    for r in rows:
        rid = r['id']
        if rid not in best or r['revision'] > best[rid]['revision']:
            best[rid] = r
    week_start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    week_end = week_start + timedelta(days=7)
    total = 0
    for r in best.values():
        if r['deleted'] or r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if week_start <= started < week_end:
            total += r['seconds']
    return total // 60
