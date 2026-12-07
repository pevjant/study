from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    end = start + timedelta(days=7)
    # ID별로 revision이 가장 큰 원본을 전체 입력에서 한 번만 선택
    latest = {}
    for r in rows:
        rid = r['id']
        cur = latest.get(rid)
        if cur is None or r['revision'] > cur['revision']:
            latest[rid] = r
    total = 0
    for r in latest.values():
        if r['deleted'] or r['who'] != person:
            continue
        st = datetime.fromisoformat(r['started']).astimezone(KST)
        if start <= st < end:
            total += r['seconds']
    # 선택된 seconds를 모두 더한 뒤 정수 분으로 한 번만 내림
    return total // 60
