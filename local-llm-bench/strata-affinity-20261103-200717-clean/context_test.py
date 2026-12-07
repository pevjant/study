import hashlib,json,random,sys,time,urllib.request
from pathlib import Path
import psutil
import run_experiment as b
sys.path.insert(0,r'C:\Users\me\nvfp4-quality-results')
import quality_tune as q
b.psutil=psutil;b.q=q
b.PRODUCTION=Path(r'C:\Users\me\Workspace\Strata\strata-nvfp4.json')
b.BASE=json.loads((b.OUT/'production-snapshot.json').read_text(encoding='utf-8'))
b.TOPO=json.loads((b.OUT/'topology.json').read_text(encoding='utf-8'))
b.OTHER_CPUS=[i for core in b.TOPO['cores'] for i in core if i not in b.TOPO['vcache']['cpus']]

def document(n):
 rng=random.Random(918274)
 values=['%08X'%rng.getrandbits(32) for _ in range(n)]
 text='\n'.join('Record %05d: value=%s.'%(i,v) for i,v in enumerate(values))
 ids=[17,n//2,n-17]
 expected={str(i):values[i] for i in ids}
 prompt=text+'\nUse only the records above. Return only a JSON object mapping the record numbers '+','.join(map(str,ids))+' to their exact value strings.'
 return prompt,expected,text

def token_count(prompt):
 body={'model':b.BASE['model_name'],'messages':[{'role':'user','content':prompt}],'max_tokens':256,'thinking':{'type':'disabled'}}
 req=urllib.request.Request(b.URL+'/v1/messages/count_tokens',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=120) as r: return json.load(r)['input_tokens']

def sized_document(target):
 n=max(100,target//18)
 for _ in range(5):
  prompt,expected,body=document(n);tokens=token_count(prompt)
  if target-1000<=tokens<=target: return prompt,expected,body,tokens
  n=max(100,int(n*(target-400)/tokens))
 raise RuntimeError('Unable to size document safely')

if __name__=='__main__':
 arm=sys.argv[1];ram=sys.argv[2] if len(sys.argv)>2 else '41';name='context262-'+arm+'-ram'+ram
 prior=json.loads((b.OUT/(arm+'-startup.json')).read_text(encoding='utf-8'))
 changes={'--max-context':'262144','--resident-budget-gib':ram}
 for key in ['--pool-cores','--pool-tasks','--pcie-frac']:
  args=prior['config']['args']
  if key in args: changes[key]=args[args.index(key)+1]
 rows=[];probes=[]
 try:
  c,m=b.start(name,changes,prior['placement']['workers']);before=m['totals']['requests']
  free=q.memory();b.save(name+'-headroom.json',free)
  if free['free_gib']<2.5: raise RuntimeError('Less than 2.5 GiB physical RAM free at startup; lower resident budget before testing long input')
  with b.Sampler(name) as sampler:
   b.request('Explain KV caching in one sentence.',64)
   sampler.phase='performance'
   for repeat in range(3):
    for kind,prompt in q.PROMPTS:
     sampler.label=kind+':'+str(repeat);r=b.request(prompt);r.update(kind=kind,repeat=repeat);rows.append(r)
     b.save(name+'-requests.json',rows)
     assert r['tokens']==384 and r['finish']=='length'
   sampler.phase='long_context'
   for target in [32000,260000]:
    prompt,expected,body,count=sized_document(target)
    (b.OUT/(name+'-prompt-'+str(target)+'.txt')).write_text(prompt,encoding='utf-8')
    sampler.label=str(target)
    row=b.request(prompt,256,False,timeout=2400)
    try: row['pass']=q.parse_answer(row['text'])==expected
    except (ValueError,TypeError): row['pass']=False
    row.update(target=target,counted_tokens=count,expected=expected,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest());probes.append(row)
    b.save(name+'-long-probes.json',probes)
    assert target-1500<=row['prompt_tokens']<=262144-264,'Actual prompt length differed from counted input'
    assert row['finish']=='stop','Lookup answer was truncated'
   sampler.phase='long_decode';sampler.label='long_design'
   prompt=body+'\n'+q.PROMPTS[2][1]
   long_decode=b.request(prompt,384,False,timeout=2400)
   b.save(name+'-long-decode.json',long_decode)
   assert long_decode['prompt_tokens']>258000 and long_decode['tokens']==384 and long_decode['finish']=='length'
  end=b.get('/metrics');count=end['totals']['requests']-before
  result={'config':c,'summary':b.summary(rows),'performance':rows,'resources':sampler.stats(),'long_probes':probes,'long_decode':long_decode,'start':m,'end':end,'requests_delta':count,'expected_requests':13}
  b.save(name+'.json',result)
  print(json.dumps({'arm':name,**result['summary'],**result['resources'],'actual_context':end['engine']['context'],'actual_arena_mib':end['engine']['arena_mib'],'long_results':[{'tokens':x['prompt_tokens'],'prompt_ms':x['prompt_ms'],'pass':x['pass']} for x in probes],'long_decode_tok_s':long_decode['decode'],'requests_delta':count}),flush=True)
  assert count==13,'Foreign request interference'
  assert all(x['pass'] for x in probes),'Long-context retrieval failed'
 finally:
  if b.OWNED:
   try: b.idle()
   except (OSError,ValueError): pass
   b.restart(b.PRODUCTION)
   print('RESTORED_PRODUCTION',flush=True)
