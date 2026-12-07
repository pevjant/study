from datetime import datetime, timedelta, timezone

# KST = UTC+09:00, fixed offset (no daylight saving time).
KST = timezone(timedelta(hours=9))


def minutes(rows, person, monday):
    """Total whole minutes logged by ``person`` during the KST week starting ``monday``.

    * Row order is not trusted: for each ``id`` the row with the greatest
      ``revision`` is selected exactly once from the entire input.  Rows that
      share an id and a revision carry identical content, so any of them is
      equivalent.
    * ``deleted``, ``who`` and ``started`` are judged only from that selected
      latest copy of each id.
    * ``started`` is an ISO timestamp carrying a UTC offset; it counts when it
      falls in [that KST Monday 00:00, next KST Monday 00:00).
    * The surviving ``seconds`` are summed first and floored to whole minutes
      once at the end.

    Empty input yields 0.  The input rows are never modified.
    """
    start = datetime(monday.year, monday.month, monday.day, tzinfo=KST)
    stop = start + timedelta(days=7)

    latest = {}
    for r in rows:
        rid = r['id']
        rev = r['revision']
        current = latest.get(rid)
        if current is None or rev > current['revision']:
            latest[rid] = r

    total = 0
    for r in latest.values():
        if r['deleted']:
            continue
        if r['who'] != person:
            continue
        started = datetime.fromisoformat(r['started']).astimezone(KST)
        if start <= started < stop:
            total += r['seconds']

    return total // 60
