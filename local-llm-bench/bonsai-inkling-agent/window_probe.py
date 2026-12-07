"""Report the effective Splash window and measure an actual 32K-capped completion separately."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

base = 'http://127.0.0.1:18196'
model = json.load(urlopen(base+'/v1/models'))['data'][0]
plan = json.load(urlopen(base+'/status'))['memory_plan']
body = dict(model=model['id'], messages=[dict(role='user', content=Path('coding-prompt.txt').read_text())], reasoning_effort='minimal', max_completion_tokens=32768)
req = Request(base+'/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
import time
start = time.monotonic()
with urlopen(req, timeout=1500) as response:
    result = json.load(response)
choice = result['choices'][0]
report = dict(model=model, requested_output=32768, window=plan['budget']['context_bounds'], physical=plan['device']['physical_memory_bytes'], kv_page_bytes=plan['model']['kv_page_bytes'], kv_page_tokens=plan['model']['kv_page_tokens'], seconds=time.monotonic()-start, usage=result['usage'], finish=choice['finish_reason'], answer=choice['message'].get('content'))
Path('probe.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)); print('PROBE',report['window'], report['usage'], report['finish'],flush=True)
