from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")


def minutes(rows, person, monday):
    latest = {}
    for r in rows:
        cur = latest.get(r['id'])
        if cur is None or r['revision'] > cur['revision']:
            latest[r['id']] = r
    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)
    total = 0
    for r in latest.values():
        if r.get('deleted') or r['who'] != person:
            continue
        s = datetime.fromisoformat(r['started']).astimezone(KST)
        if start <= s < end:
            total += r['seconds']
    return total // 60
