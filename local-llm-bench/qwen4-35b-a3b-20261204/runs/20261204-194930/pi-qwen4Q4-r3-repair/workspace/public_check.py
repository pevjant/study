from datetime import date
from worklog import minutes
r=dict(id='a', revision=1, who='kim', started='2026-11-22T16:00:00+00:00', seconds=3600, deleted=False)
assert minutes([r], 'kim', date(2026,11,23)) == 60
print('public example passed')
