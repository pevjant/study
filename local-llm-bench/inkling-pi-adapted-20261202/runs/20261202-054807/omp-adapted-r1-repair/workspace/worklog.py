from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")


def minutes(rows, person, monday):
    best = {}
    for r in rows:
        cur = best.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            best[r['id']] = r
    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)
    total = 0
    for r in best.values():
        if r['deleted'] or r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started'])
        if start <= started < end:
            total += r['seconds']
    return total // 60
