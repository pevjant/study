from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9), 'KST')


def _parse_started(value):
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if text.endswith(('Z', 'z')):
            text = text[:-1] + '+00:00'
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt


def minutes(rows, person, monday):
    latest = {}
    for r in rows or []:
        rid = r.get('id')
        rev = r.get('revision', 0)
        cur = latest.get(rid)
        if cur is None or rev > cur.get('revision', 0):
            latest[rid] = r

    start = datetime(monday.year, monday.month, monday.day, 0, 0, 0, tzinfo=KST)
    end = start + timedelta(days=7)

    total = 0
    for r in latest.values():
        if r.get('deleted'):
            continue
        if r.get('who') != person:
            continue
        dt = _parse_started(r['started'])
        if not (start <= dt < end):
            continue
        total += r['seconds']
    return total // 60
