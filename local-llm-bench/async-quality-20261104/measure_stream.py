"""Measure client-observed first reasoning/content latency without server changes."""
import json
from pathlib import Path
import time
import urllib.request

OUT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:18080'

def get(path):
    with urllib.request.urlopen(BASE+path, timeout=20) as r:
        return json.load(r)

health = get('/health')
assert health['loaded'] and health['model'] == 'qwen3.8-flash-next-nvfp4-gptq'
initial = get('/metrics')
assert initial['live']['state'] == 'idle' and not initial['live'].get('queued')
prompts = [
    ('lru', 'Write a Python LRU cache with get and put, capacity zero handling, O(1) operations, and a small executable example. Explain the invariant briefly.'),
    ('intervals', 'Implement merge_intervals in Python for real closed intervals with integer endpoints. Merge overlapping or equal endpoints only, preserve gaps, do not mutate inputs. Include three assert tests and explain complexity.'),
    ('android', 'Explain how to collect a cold Kotlin Flow in an Android Fragment using viewLifecycleOwner and repeatOnLifecycle(STARTED). Give a complete focused Kotlin example and explain cancellation on leaving STARTED and destruction of the view.')
]
results = []
for name, prompt in prompts:
    body = {'model':health['model'], 'messages':[{'role':'user','content':prompt}], 'temperature':0, 'max_tokens':1024, 'chat_template_kwargs':{'enable_thinking':True}, 'stream':True, 'stream_options':{'include_usage':True}}
    req = urllib.request.Request(BASE+'/v1/chat/completions', data=json.dumps(body).encode(), headers={'Content-Type':'application/json'})
    first = reasoning = content = None
    final = {}
    text = thought = ''
    events = 0
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=300) as stream:
        headers_time = time.perf_counter()-start
        for line in stream:
            if not line.startswith(b'data:'):
                continue
            data = line[5:].strip()
            if data == b'[DONE]':
                break
            event = json.loads(data)
            now = time.perf_counter()-start
            if 'error' in event:
                raise RuntimeError(event['error'])
            events += 1
            for choice in event.get('choices', []):
                delta = choice.get('delta', {})
                r = delta.get('reasoning_content') or delta.get('reasoning') or ''
                c = delta.get('content') or ''
                if r or c:
                    if first is None: first = now
                if r:
                    if reasoning is None: reasoning = now
                    thought += r
                if c:
                    if content is None: content = now
                    text += c
                if choice.get('finish_reason'): final['finish'] = choice['finish_reason']
            for key in ('usage','timings'):
                if event.get(key): final[key] = event[key]
    row = {'case':name,'prompt':prompt,'thinking':True,'max_tokens':1024,'headers_s':headers_time,'first_token_s':first,'first_reasoning_s':reasoning,'first_content_s':content,'wall_s':time.perf_counter()-start,'events':events,'content':text,'reasoning':thought,**final}
    results.append(row)
    (OUT/'final-stream-timings.json').write_text(json.dumps({'health':health,'initial':initial,'runs':results},indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in row.items() if k not in ('prompt','content','reasoning')}),flush=True)
end = get('/metrics')
assert end['totals']['requests']-initial['totals']['requests']==len(results), 'Foreign request overlap'
(OUT/'final-stream-timings.json').write_text(json.dumps({'health':health,'initial':initial,'end':end,'runs':results},indent=2),encoding='utf-8')
print('STREAM_MEASUREMENT_COMPLETE',flush=True)
