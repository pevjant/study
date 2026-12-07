"""Enable only asynchronous expert placement; preserve thinking configuration."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
P = Path(r'C:\Users\me\Workspace\Strata\strata-nvfp4.json')
sys.path.insert(0, r'C:\Users\me\coding-experts-20261104')
import coding_experiment as c
_, h, q = c.dependencies()
h.OUT = OUT
original = P.read_bytes()
expected = json.loads((OUT / 'completed.json').read_text())
assert hashlib.sha256(original).hexdigest() == expected['production_sha256'], 'External production change'
base = json.loads(original)
assert '--adapt-async' not in base['args']
profile = Path(base['args'][base['args'].index('--expert-profile')+1])
assert c.digest(profile) == expected['profile_sha256']
h.idle()
backup = P.with_name('strata-nvfp4.before-async-20261104.json')
if backup.exists():
    assert backup.read_bytes() == original
else:
    with backup.open('xb') as f:
        f.write(original)
target = copy.deepcopy(base)
target['args'] += ['--adapt-async', '1']
check = copy.deepcopy(target)
del check['args'][-2:]
assert check == base
updated = (json.dumps(target, indent=2)+'\n').encode()
stage = P.with_suffix('.async-stage.json')
with stage.open('xb') as f:
    f.write(updated)
assert P.read_bytes() == original
os.replace(stage, P)
try:
    h.BASE = target
    startup = h.restart(P)
    assert startup['engine']['context'] == 262144
    assert startup['engine']['model'] == base['model_name']
    rows = []
    for name, prompt, answer in [('arithmetic','Compute 17*23. Return only JSON {"answer": integer}.',391),('flow','In one coroutine collect the same cold Flow twice sequentially to completion. Its builder increments an initially zero counter once per collection. Return only JSON {"answer": integer} for the final counter.',2)]:
        row = h.request(prompt, 4096, True, 300)
        rows.append(row)
        (OUT/'async-thinking-smoke.json').write_text(json.dumps(rows, indent=2))
        assert row['finish'] == 'stop' and json.loads(row['text']) == {'answer': answer}, name
    end = h.idle()
    assert P.read_bytes() == updated and c.digest(profile) == expected['profile_sha256']
    (OUT/'async-applied.json').write_text(json.dumps({'changed':['args: --adapt-async 1'],'thinking_config_changed':False,'smoke_enable_thinking':True,'backup':str(backup),'production_sha256':c.digest(P),'startup':startup,'end':end,'smoke':rows},indent=2))
    print('ASYNC_APPLIED_THINKING_SMOKE_OK', flush=True)
except Exception:
    if P.read_bytes() == updated:
        stage.write_bytes(original)
        os.replace(stage, P)
        h.BASE = base
        h.restart(P)
        print('ROLLED_BACK', flush=True)
    raise
