import copy, ctypes, json, re, statistics, subprocess, sys, threading, time, urllib.request
from pathlib import Path
ROOT = Path(r'C:\Users\me\Workspace\Strata')
OUT = Path(r'C:\Users\me\nvfp4-quality-results')
BASE = json.loads((ROOT / 'strata-nvfp4.json').read_text(encoding='utf-8'))
URL = 'http://127.0.0.1:8080'
MODEL = BASE['model_name']
ARMS = {'tail7': (7, {}), 'safe40': (0, {}), 'ram42': (0, {'--resident-budget-gib': '42'}), 'workers8': (0, {'--pool-workers': '8'}), 'pcie04': (0, {'--pcie-frac': '0.40'}), 'pcie01': (0, {'--pcie-frac': '0.10'})}
ARMS.update({'prefill2048': (0, {'--prefill':'2048'}), 'ram32': (0, {'--resident-budget-gib':'32'})})
ARMS.update({'post40': (0, {}), 'post42': (0, {'--resident-budget-gib':'42'}), 'post44': (0, {'--resident-budget-gib':'44'})})
ARMS.update({'post41': (0, {'--resident-budget-gib':'41'}), 'tasks192': (0, {'--resident-budget-gib':'41','--pool-tasks':'192'})})
QUESTIONS = [
 ('arithmetic', 'A shop sells 17 items at 2400 won each. Apply a 15 percent discount to the total then add 3000 won shipping. Return only JSON with integer key total.', {'total': 37680}),
 ('python_alias', 'What is printed? a=[[0]*2]*3; a[0][1]=7; b=[row[:] for row in a]; b[1][0]=9; print(a,b). Return only JSON with keys a and b holding the two lists.', {'a': [[0,7],[0,7],[0,7]], 'b': [[0,7],[9,7],[0,7]]}),
 ('intervals', 'Merge overlapping or touching half-open intervals [8,10), [1,4), [3,6), [10,12), [20,21). Return only JSON with intervals as lists and total as union length.', {'intervals': [[1,6],[8,12],[20,21]], 'total': 10}),
 ('logic', 'A is older than B. C is younger than B but older than D. E is older than A. Return only JSON with order as an array of names from youngest to oldest.', {'order': ['D','C','B','A','E']}),
 ('sql_null', 'SQL rows (id,amount): (1,10),(2,NULL),(3,0),(4,10). SELECT COUNT(*),COUNT(amount),SUM(amount),COUNT(DISTINCT amount). Return only JSON with result as the four integers in order.', {'result': [4,3,20,2]}),
 ('transactions', 'Balance is 100. Process ordered events, deduplicating by id (first occurrence wins): a +30, b -20, a +30, c -5, b -99, d +10. Return only JSON with balance and applied (list of ids).', {'balance':115, 'applied':['a','b','c','d']}),
 ('unicode', 'JSON input: {"name":"\uc11c\uc6b8","note":"\u6771\u4eac","count":"007","enabled":false}. Keep name unchanged, convert count to integer, omit note, preserve enabled as boolean. Return only the resulting JSON object.', {'name':'\uc11c\uc6b8','count':7,'enabled':False}),
 ('units', 'A 131072 token KV cache uses 1536 bytes per token. Calculate exact size in MiB (2^20 bytes). Return only JSON with mib as a number.', {'mib':192})]
PROMPTS = [
 ('korean','Write a Korean-language design review about LLM inference latency. Analyze prefill, decode, KV cache, memory bandwidth and concurrency with specific tradeoffs. Use eight sections and at least 900 Korean words without repeating sentences.'),
 ('code','Implement a Python 3.13 bounded asynchronous connection pool with acquisition timeout, cancellation safety, FIFO fairness and graceful close. Include type hints and tests. Return a complete module, not prose.'),
 ('design','Write a design review for a multi-tenant billing event store. Cover idempotency, schema evolution, corruption recovery, authorization, snapshots and rollback with concrete failure scenarios. Write at least 900 words.')]
class Memory(ctypes.Structure):
 _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ('total','free','commit_limit','commit_free','virtual_total','virtual_free','extended')]
def memory():
 m=Memory(); m.length=ctypes.sizeof(m)
 if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): raise ctypes.WinError()
 return {'free_gib':m.free/2**30,'commit_free_gib':m.commit_free/2**30}
def cpu_times():
 a,b,c=(ctypes.c_ulonglong() for _ in range(3))
 if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(a),ctypes.byref(b),ctypes.byref(c)): raise ctypes.WinError()
 return a.value,b.value+c.value
def get(path):
 with urllib.request.urlopen(URL+path,timeout=10) as r: return json.load(r)
def request(prompt,limit,thinking=False):
 data={'model':MODEL,'messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':limit,'chat_template_kwargs':{'enable_thinking':thinking}}
 req=urllib.request.Request(URL+'/v1/chat/completions',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
 start=time.perf_counter()
 with urllib.request.urlopen(req,timeout=240) as r: d=json.load(r)
 wall=time.perf_counter()-start; t=d.get('timings',{}); c=d['choices'][0]; n=d['usage']['completion_tokens']
 return {'wall':wall,'tokens':n,'e2e':n/wall,'decode':t.get('predicted_per_second'), 'prompt_ms':t.get('prompt_ms'),'prompt_tokens':d['usage']['prompt_tokens'],'finish':c['finish_reason'],'text':c['message'].get('content') or '', 'draft':t.get('draft_n',0),'accepted':t.get('draft_n_accepted',0)}
def parse_answer(text):
 text=text.strip()
 if text.startswith('```'):
  text=re.sub(r'^```(?:json)?\s*','',text); text=re.sub(r'\s*```$','',text)
 return json.loads(text)
def long_correct(text):
 d=parse_answer(text)
 return d in ({'tenant':'T03','retry':1,'checksum':70104},{'tenant':'T03','retry':1,'checksum':'70104'})
def start(name):
 tail,changes=ARMS[name]; cfg=copy.deepcopy(BASE)
 cfg.setdefault('env',{})['STRATA_ROUTE_TAIL_SKIP']=str(tail)
 for key,value in changes.items():
  if key in cfg['args']: cfg['args'][cfg['args'].index(key)+1]=value
  else: cfg['args'] += [key,value]
 cfg['log']=str(OUT/(name+'.log'))
 path=ROOT/('quality-'+name+'.json'); path.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
 subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',r'C:\Users\me\restart_strata.ps1','-Cfg',str(path)],check=True,timeout=45)
 deadline=time.monotonic()+240
 while time.monotonic()<deadline:
  try:
   h=get('/health')
   if h.get('loaded') and h.get('model')==MODEL:
    e=get('/metrics')['engine']
    if e.get('version')!='0.1.56': raise RuntimeError('Wrong engine')
    return cfg,e
  except (OSError,ValueError): pass
  time.sleep(3)
 raise TimeoutError('Server startup timeout')
def monitor(stop,samples):
 prev=cpu_times()
 while not stop.wait(2):
  try:
   now=cpu_times(); dt=now[1]-prev[1]; m=memory(); m['cpu_percent']=100*(1-(now[0]-prev[0])/dt) if dt else 0; prev=now
   r=subprocess.run(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,power.draw,temperature.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=8)
   m['gpu']= [float(x.strip()) for x in r.stdout.strip().split(',')] if r.returncode==0 else []
   samples.append(m)
  except Exception as exc: samples.append({'error':str(exc)})
def bench(name,restart=True):
 cfg,engine=start(name) if restart else (BASE,get('/metrics')['engine'])
 before=get('/metrics').get('totals',{}).get('requests',0)
 rows=[]; quality=[]; samples=[]; stop=threading.Event(); thread=threading.Thread(target=monitor,args=(stop,samples),daemon=True); thread.start()
 try:
  request('Explain KV caching in one sentence.',64)
  for key,prompt,expected in QUESTIONS:
   row=request(prompt,192)
   try: row['pass']=parse_answer(row['text'])==expected
   except (ValueError,TypeError): row['pass']=False
   row.update(kind=key,expected=expected); quality.append(row)
  for repeat in range(2):
   for key,prompt in PROMPTS:
    row=request(prompt,384); row.update(kind=key,repeat=repeat); rows.append(row)
  records='\n'.join('Record %03d: tenant=T%02d; retry=%d; checksum=%05d.'%(i,i%17,i%4,(i*7919)%99991) for i in range(220))
  longrow=request(records+'\nBased only on the records above, give the tenant, retry and checksum for Record 173. Return JSON only with keys tenant, retry, checksum.',192)
  try: longrow['pass']=long_correct(longrow['text'])
  except (ValueError,TypeError): longrow['pass']=False
 finally:
  stop.set(); thread.join(timeout=12)
 after=get('/metrics'); count=after.get('totals',{}).get('requests',0)-before
 result={'arm':name,'config':cfg,'engine_start':engine,'engine_end':after['engine'],'quality':quality,'performance':rows,'long_context':longrow,'resources':samples,'requests_delta':count,'expected_requests':16,
 'summary':{'correct':sum(x['pass'] for x in quality),'quality_total':len(quality),'long_correct':longrow['pass'],'median_e2e':statistics.median(x['e2e'] for x in rows),'median_decode':statistics.median(x['decode'] for x in rows),'min_free_gib':min(x['free_gib'] for x in samples if 'free_gib' in x),'max_cpu_percent':max(x['cpu_percent'] for x in samples if 'cpu_percent' in x),'max_gpu_percent':max((x['gpu'][0] for x in samples if x.get('gpu')),default=None)}}
 (OUT/(name+'.json')).write_text(json.dumps(result,indent=2,ensure_ascii=True),encoding='utf-8')
 print(json.dumps({'arm':name,**result['summary'],'requests_delta':count,'long_prompt_tokens':longrow['prompt_tokens'],'long_prompt_ms':longrow['prompt_ms']}),flush=True)
 if count!=16: raise RuntimeError('Foreign traffic or request accounting mismatch')
 if any(x['tokens']!=384 or x['finish']!='length' for x in rows): raise RuntimeError('Performance workload ended early')
 return result
if __name__=='__main__':
 assert parse_answer('```json\n{"x":1}\n```')=={'x':1}
 assert len(QUESTIONS)==8 and len(PROMPTS)==3
 assert long_correct('{"tenant":"T03","retry":1,"checksum":"70104"}')
 assert not long_correct('{"tenant":"T03","retry":1,"checksum":"70105"}')
 OUT.mkdir(exist_ok=True)
 (OUT/'original-config.json').write_text(json.dumps(BASE,indent=2),encoding='utf-8') if not (OUT/'original-config.json').exists() else None
 for name in sys.argv[1:]: bench(name)
