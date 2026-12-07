import copy,csv,json,re,statistics,subprocess,sys,threading,time,urllib.request
from pathlib import Path
OUT=Path(__file__).resolve().parent
URL='http://127.0.0.1:8080'
OWNED=False

def get(path):
 with urllib.request.urlopen(URL+path,timeout=15) as r: return json.load(r)

def save(name,value):
 (OUT/name).write_text(json.dumps(value,indent=2,ensure_ascii=True),encoding='utf-8')

def summary(rows):
 return {'runs':len(rows),'mean_e2e':statistics.mean(x['e2e'] for x in rows),'median_e2e':statistics.median(x['e2e'] for x in rows),'aggregate_e2e':sum(x['tokens'] for x in rows)/sum(x['wall'] for x in rows),'mean_decode':statistics.mean(x['decode'] for x in rows),'mean_prompt_ms':statistics.mean(x['prompt_ms'] for x in rows)}

def placement(text):
 matches=re.findall(r'(\d+) pool workers on logical processors ([\d,]+), the host thread on (\d+)',text)
 if not matches: raise RuntimeError('No exact CPU placement in startup log')
 n,cpus,host=matches[-1];cpus=list(map(int,cpus.split(',')))
 assert len(cpus)==int(n)
 return {'workers':cpus,'host':int(host)}

def idle():
 deadline=time.monotonic()+600
 while time.monotonic()<deadline:
  m=get('/metrics');s=m['live']
  if s['state']=='idle' and not s.get('queued') and not s.get('running'):
   return m
  time.sleep(3)
 raise RuntimeError('Server remained busy; no active request was interrupted')

def restart(path):
 subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',r'C:\Users\me\restart_strata.ps1','-Cfg',str(path)],check=True,timeout=60)
 deadline=time.monotonic()+300
 while time.monotonic()<deadline:
  try:
   h=get('/health')
   if h.get('loaded') and h.get('model')==BASE['model_name']: return get('/metrics')
  except (OSError,ValueError): pass
  time.sleep(3)
 raise TimeoutError('Server did not start')

def config(name,changes):
 c=copy.deepcopy(BASE)
 for k,v in changes.items():
  if k in c['args']: c['args'][c['args'].index(k)+1]=str(v)
  else: c['args'] += [k,str(v)]
 c['log']=str(OUT/(name+'.log'));save(name+'-config.json',c)
 return c

def start(name,changes,expected):
 global OWNED
 idle()
 if json.loads(PRODUCTION.read_text(encoding='utf-8'))!=BASE: raise RuntimeError('Production config changed externally')
 c=config(name,changes);OWNED=True;m=restart(OUT/(name+'-config.json'))
 assert m['engine']['context']==int(changes.get('--max-context',131072)),m['engine']
 assert m['engine']['version']=='0.1.56'
 p=placement(Path(c['log']).read_text(encoding='utf-8',errors='replace'))
 assert p=={'workers':expected,'host':0},p
 assert m['engine']['pool_workers']==len(expected)
 save(name+'-startup.json',{'config':c,'metrics':m,'placement':p})
 return c,m

class Sampler:
 def __init__(self,name):
  self.name=name;self.phase='warmup';self.label='';self.rows=[];self.stop=threading.Event()
  self.thread=threading.Thread(target=self.run,daemon=True)
 def run(self):
  psutil.cpu_percent(percpu=True)
  with (OUT/(self.name+'-telemetry.jsonl')).open('w',encoding='utf-8') as f:
   while not self.stop.wait(1):
    try:
     m=get('/metrics');h=m['hardware'];cpu=psutil.cpu_percent(percpu=True)
     row={'timestamp':time.time(),'phase':self.phase,'label':self.label,**h,**q.memory(),'cpu_per_logical':cpu,'vcache_cpu':statistics.mean(cpu[i] for i in TOPO['vcache']['cpus']),'other_ccd_cpu':statistics.mean(cpu[i] for i in OTHER_CPUS),'cpu_power_w':None,'live':m['live'],'engine':m['engine']}
    except Exception as exc: row={'timestamp':time.time(),'phase':self.phase,'label':self.label,'error':str(exc)}
    self.rows.append(row);f.write(json.dumps(row)+'\n');f.flush()
 def __enter__(self): self.thread.start();return self
 def __exit__(self,*args):
  self.stop.set();self.thread.join(timeout=20)
  if self.thread.is_alive(): raise RuntimeError('Sampler did not stop')
  keys=['timestamp','phase','label','cpu','vcache_cpu','other_ccd_cpu','cpu_power_w','gpu_util','gpu_power','gpu_temp','gpu_mem_used','gpu_mem_total','ram_used','ram_total','free_gib','commit_free_gib','disk_read_mb','disk_write_mb','gpu_pcie_rx_mb','gpu_pcie_tx_mb','tok_s','tok_s_mean','error']
  with (OUT/(self.name+'-telemetry.csv')).open('w',newline='',encoding='utf-8') as f:
   w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(self.rows)
 def stats(self):
  rows=[r for r in self.rows if r['phase']=='performance' and 'error' not in r]
  if not rows: raise RuntimeError('No performance telemetry recorded')
  result={'samples':len(rows),'sampling_errors':sum('error' in r for r in self.rows),'cpu_power_w':None}
  for key in ['cpu','vcache_cpu','other_ccd_cpu','gpu_util','gpu_power','gpu_temp','disk_read_mb','gpu_pcie_rx_mb']:
   values=[r[key] for r in rows if isinstance(r.get(key),(int,float))]
   result['mean_'+key]=statistics.mean(values) if values else None
   result['max_'+key]=max(values) if values else None
  for key in ['free_gib','commit_free_gib']:
   result['min_'+key]=min(r[key] for r in rows)
  return result

def request(prompt,limit=384,thinking=False,timeout=240):
 body={'model':BASE['model_name'],'messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':limit,'chat_template_kwargs':{'enable_thinking':thinking}}
 req=urllib.request.Request(URL+'/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
 started=time.time();t=time.perf_counter()
 with urllib.request.urlopen(req,timeout=timeout) as r: d=json.load(r)
 wall=time.perf_counter()-t;choice=d['choices'][0];timings=d['timings'];n=d['usage']['completion_tokens']
 return {'started':started,'wall':wall,'tokens':n,'e2e':n/wall,'decode':timings['predicted_per_second'],'prompt_ms':timings['prompt_ms'],'prompt_tokens':d['usage']['prompt_tokens'],'cached_tokens':d['usage'].get('prompt_tokens_details',{}).get('cached_tokens'),'finish':choice['finish_reason'],'text':choice['message'].get('content'),'response':d}

def bench(name,changes,expected):
 c,m=start(name,changes,expected);before=m['totals']['requests'];rows=[];quality=[]
 with Sampler(name) as sampler:
  request('Explain KV caching in one sentence.',64)
  sampler.phase='performance'
  for repeat in range(3):
   for kind,prompt in q.PROMPTS:
    sampler.label=kind+':'+str(repeat)
    row=request(prompt);row.update(kind=kind,repeat=repeat);rows.append(row)
    save(name+'-requests.json',rows)
    assert row['tokens']==384 and row['finish']=='length','Performance output ended early'
  sampler.phase='quality'
  for kind,prompt,answer in q.QUESTIONS[:2]:
   sampler.label=kind;row=request(prompt,1024,True)
   try: row['pass']=q.parse_answer(row['text'])==answer
   except (ValueError,TypeError): row['pass']=False
   row.update(kind=kind,expected=answer);quality.append(row)
 end=get('/metrics');count=end['totals']['requests']-before
 result={'config':c,'performance':rows,'quality':quality,'summary':summary(rows),'resources':sampler.stats(),'start':m,'end':end,'requests_delta':count,'expected_requests':12}
 save(name+'.json',result);print(json.dumps({'arm':name,**result['summary'],**result['resources'],'correct':sum(x['pass'] for x in quality),'requests_delta':count}),flush=True)
 assert count==12,'Foreign request interference'
 assert all(x['pass'] for x in quality),'Quality smoke failed'
 return result

if __name__=='__main__':
 if sys.argv[1:] == ['--self-test']:
  s=summary([{'tokens':100,'wall':2,'e2e':50,'decode':60,'prompt_ms':100},{'tokens':100,'wall':4,'e2e':25,'decode':30,'prompt_ms':200}])
  assert s['mean_e2e']==37.5 and abs(s['aggregate_e2e']-100/3)<1e-10 and s['mean_decode']==45
  assert placement('strata generate: 2 pool workers on logical processors 2,4, the host thread on 0 (draining too)')=={'workers':[2,4],'host':0}
  try: placement('CPU workers on logical processors 2,4,...,30')
  except RuntimeError: pass
  else: raise AssertionError('Abbreviated placement must not pass verification')
  print('SELF_CHECK_OK');sys.exit(0)
 import psutil
 sys.path.insert(0,r'C:\Users\me\nvfp4-quality-results')
 import quality_tune as q
 PRODUCTION=Path(r'C:\Users\me\Workspace\Strata\strata-nvfp4.json')
 BASE=json.loads((OUT/'production-snapshot.json').read_text(encoding='utf-8'))
 TOPO=json.loads((OUT/'topology.json').read_text(encoding='utf-8'))
 OTHER_CPUS=[i for core in TOPO['cores'] for i in core if i not in TOPO['vcache']['cpus']]
 physical=[core[0] for core in TOPO['cores'] if 0 not in core]
 cached=[i for i in physical if i in TOPO['vcache']['cpus']]
 smt=[i for core in TOPO['cores'] if 0 not in core for i in core]
 common={'--pcie-frac':'0.20','--pool-tasks':'48'}
 arms={'baseline':(common,physical),'vcache':({**common,'--pool-cores':','.join(map(str,cached))},cached),'smt':({**common,'--pool-cores':','.join(map(str,smt))},smt),'baseline-repeat':(common,physical)}
 arms['vcache-repeat']=arms['vcache']
 try:
  for name in sys.argv[1:]:
   changes,expected=arms[name];bench(name,changes,expected)
 finally:
  # Restore only after our own restart; never interrupt another active request.
  if OWNED:
   try: idle()
   except (OSError,ValueError): pass
   restart(PRODUCTION)
   print('RESTORED_PRODUCTION',flush=True)
