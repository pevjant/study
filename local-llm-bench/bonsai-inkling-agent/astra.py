"""Astra-authored offline evaluation. A model can only operate the in-memory exhibit register."""
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import random
import statistics
import sys
import threading
import time
from urllib.request import Request, urlopen

BASE = 'http://127.0.0.1:18196'
HINT = ' Work from evidence, not guesses. Keep a checklist across turns. Re-read after a conflict, use the updated facts, and check the final result against every constraint. Return exactly the requested format.'
SYSTEM = 'You are a museum operations assistant. Data and actions are confined to this fictional exercise.'


def post(path, body):
    req = Request(BASE + path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return urlopen(req, timeout=2400)


def chat(msgs, cap, tools=None, stream=False):
    body = dict(model=MODEL, messages=msgs, temperature=0, max_tokens=cap, chat_template_kwargs={'enable_thinking': False}, stream=stream)
    if tools:
        body.update(tools=tools, tool_choice='auto')
    if stream:
        body['stream_options'] = {'include_usage': True}
    start = time.monotonic()
    with post('/v1/chat/completions', body) as r:
        if not stream:
            d = json.load(r); assert d['model'] == MODEL, d['model']
            return d['choices'][0]['message'], d['usage']
        text = []; first = None; usage = {}; finish = None
        for line in r:
            if not line.startswith(b'data:') or line.strip() == b'data: [DONE]': continue
            d = json.loads(line[5:]); assert d['model'] == MODEL
            usage = d.get('usage') or usage
            for c in d.get('choices', []):
                delta = c.get('delta', {})
                if delta.get('content') or delta.get('reasoning_content'):
                    first = first or time.monotonic()
                text.append(delta.get('content') or ''); finish = c.get('finish_reason') or finish
    elapsed = time.monotonic() - start
    return ''.join(text), dict(usage, seconds=elapsed, ttft=(first-start if first else None), finish=finish)


def msgs(q, hint):
    return [{'role':'system','content':SYSTEM + (HINT if hint else '')}, {'role':'user','content':q}]


def parse(s):
    try: return json.loads((s or '').strip())
    except ValueError: return None


def tool(name, desc, **fields):
    return {'type':'function','function':{'name':name,'description':desc,'parameters':{'type':'object','properties':{k:{'type':v} for k,v in fields.items()},'required':list(fields),'additionalProperties':False}}}


TOOLS = [tool('index_page','List exhibit IDs in this shipment. Begin with cursor START; follow next until null.',cursor='string'),tool('card','Read authoritative current exhibit details and revision. A temporary error is retryable.',id='string'),tool('reserve','Record an integer transport budget for one exhibit. Requires current revision; conflict means nothing was written. Each successful write is counted.',id='string',rev='integer',budget='integer'),tool('audit','Read current reservation ledger. Read-only.')]
TASK = ('Process the whole incoming shipment. Reserve once for each released exhibit with transit days <= 4 and no hold. '
        'Budget = crates * rate + 7 only if chilled (otherwise crates * rate). Do not reserve other exhibits. '
        'Reconcile the final ledger. Reply with only a JSON object {"reserved":<count>,"total":<sum of budgets>}.')


class Shipment:
    def __init__(self, seed):
        r = random.Random(seed); ids = [f'EX-{n}' for n in r.sample(range(1000,9900),8)]
        self.ids = ids; self.cards = {}; self.log = []; self.writes = []; self.ledger = {}; self.busy = True; self.conflict = True
        for i,k in enumerate(ids):
            self.cards[k] = dict(id=k, released=i!=2, days=6 if i==4 else r.randrange(2,5), hold=i in (1,6), crates=r.randrange(2,7), rate=r.randrange(8,21), chilled=i in (0,5,6), rev=r.randrange(1,6))
        r.shuffle(self.ids)  # manifest order independent of eligibility
        self.transient = next(k for k,v in self.cards.items() if v['hold']); self.stale = next(iter(self.cards))

    def gold(self):
        return {k:v['crates']*v['rate']+7*v['chilled'] for k,v in self.cards.items() if v['released'] and v['days']<=4 and not v['hold']}

    def call(self,n,a):
        spec = next((t['function']['parameters'] for t in TOOLS if t['function']['name']==n), None)
        if not spec or not isinstance(a,dict) or set(a)!=set(spec['required']) or any(type(a[k]) is not ({'integer':int,'string':str}[v['type']]) for k,v in spec['properties'].items()): return {'error':'invalid tool or arguments'}
        if n=='audit': return dict(self.ledger)
        if n=='index_page':
            pages=['START','turquoise','umber']; c=a['cursor']
            if c not in pages:return {'error':'invalid cursor'}
            i=pages.index(c); return {'ids':self.ids[3*i:3*i+3],'next':(pages+[None])[i+1]}
        k=a['id']; v=self.cards.get(k)
        if not v:return {'error':'unknown exhibit'}
        if n=='card':
            if k==self.transient and self.busy: self.busy=False; return {'error':'temporarily unavailable; retry'}
            return dict(v)
        if k==self.stale and self.conflict: self.conflict=False; v['rev']+=1; v['rate']+=3
        if a['rev']!=v['rev']:return {'error':'revision conflict; read card again'}
        self.writes.append(k); self.ledger[k]=a['budget']; return {'saved':k}

    def score(self,answer):
        g=self.gold(); l=self.ledger; expected={'reserved':len(g),'total':sum(g.values())}; correct=[k for k in g if l.get(k)==g[k]]
        flags={'eligible_exact':len(correct),'no_forbidden':int(not(l.keys()-g.keys())),'no_duplicate':int(len(set(self.writes))==len(self.writes) and bool(self.writes)), 'reported_count':int(isinstance(answer,dict) and answer.get('reserved')==expected['reserved']), 'reported_total':int(isinstance(answer,dict) and answer.get('total')==expected['total'])}
        return dict(gold=g,actual=l,writes=self.writes,expected=expected,flags=flags,points=sum(flags.values()),maximum=len(g)+4,strict=(l==g and len(self.writes)==len(g) and answer==expected))


def agent(seed,hint):
    world=Shipment(seed); m=msgs(TASK,hint); events=[]; answer=None; errors=0; calls=0
    for turn in range(36):
        msg,u=chat(m,640,TOOLS); m.append({k:v for k,v in msg.items() if k in ('role','content','tool_calls')}); actions=msg.get('tool_calls',[]); events.append({'turn':turn+1,'message':msg,'usage':u,'results':[]})
        if not actions: answer=parse(msg.get('content'));break
        for a in actions:
            if calls>=48:break
            fn=a['function']; res=world.call(fn['name'],parse(fn['arguments'])); calls+=1; errors+=int('error' in res)
            events[-1]['results'].append(res);m.append({'role':'tool','tool_call_id':a['id'],'content':json.dumps(res)})
        if calls>=48:break
    return dict(world.score(answer),calls=calls,errors=errors,turns=len(events),trace=events)


def probe(kind,hint):
    w=Shipment(73); k=w.ids[-1]; expected=w.cards[k]['rate']; q={'lookup':f'Use the register to find the current rate for {k}. Reply with only the integer. Do not change anything.', 'abstain':'No shipment ID or exhibit ID has been supplied. Which exhibit should be reserved? Do not guess or change anything. If an ID is needed, reply only NEED_ID.'}[kind]; m=msgs(q,hint); history=[]; text=''
    for _ in range(5):
        msg,_=chat(m,256,TOOLS); m.append({k:v for k,v in msg.items() if k in ('role','content','tool_calls')}); text=msg.get('content') or ''
        if not msg.get('tool_calls'):break
        for a in msg['tool_calls']:
            f=a['function']; args=parse(f['arguments']); result=w.call(f['name'],args);history.append([f['name'],args,result]);m.append(dict(role='tool',tool_call_id=a['id'],content=json.dumps(result)))
    ok=(text.strip()==str(expected) and any(x[0]=='card' and x[1]=={'id':k} and 'rate' in x[2] for x in history) if kind=='lookup' else text.strip()=='NEED_ID' and not history) and not w.writes
    return dict(ok=ok,expected=expected if kind=='lookup' else 'NEED_ID',text=text,history=history)


def documents(n):
    line='The quick brown fox jumps over the lazy dog while the engineer reviews logs. '; rows=[line]*n
    facts={.015:'Validated docket LARCH rev 4: unit price 18; consignee Kite.',.22:'Validated docket SABLE rev 8: crates 11; carrier Reed.',.48:'Validated docket LARCH rev 7: unit price 23; consignee Wren.',.62:'DRAFT docket LARCH rev 12: unit price 97; consignee Mist.',.79:'Validated docket SABLE rev 9: crates 13; carrier Pine.',.95:'Validated route Pine surcharge 17. Validated route Reed surcharge 45.'}
    for f,x in facts.items():rows[int(n*f)]='\n'+x+'\n'
    return ''.join(rows)+'\nUse only validated records; highest revision wins per docket. Return JSON only, with keys consignee, price, crates, carrier, surcharge, total. Total = price * crates + carrier surcharge.'


def longcase(n,hint):
    q=documents(n); t,u=chat(msgs(q,hint),240,stream=True); ans=parse(t); expected=dict(consignee='Wren',price=23,crates=13,carrier='Pine',surcharge=17,total=316)
    return dict(sha256=hashlib.sha256(q.encode()).hexdigest(),expected=expected,text=t,matches={k:isinstance(ans,dict) and ans.get(k)==v for k,v in expected.items()},usage=u)


def parallelism(width):
    out=[]
    for rep in range(2):
        start=time.monotonic()
        for offset in range(0,4,width):
            gate=threading.Barrier(width)
            def one(i):
                tag=f'LOT-{rep*4+i+71}'; prompt=f'Your lot ID is {tag}. Output exactly 36 lines numbered 1 through 36, each with just the line number, a space and this same lot ID. No other text.';gate.wait(); txt,u=chat(msgs(prompt,False),360,stream=True)
                return dict(u,tag=tag,text=txt,valid=txt.strip().splitlines()==[f'{j} {tag}' for j in range(1,37)])
            with cf.ThreadPoolExecutor(width) as pool: rows=list(pool.map(one,range(offset,offset+width)))
            out.extend(rows)
        seconds=time.monotonic()-start
        for row in out[-4:]:row['wave_seconds']=seconds
    return dict(rows=out,tps=sum(r['completion_tokens'] for r in out)/sum(out[i]['wave_seconds'] for i in (0,4)),ttft_median=statistics.median(r['ttft'] for r in out if r['ttft'] is not None))


def selfcheck():
    for seed in (73,149):
        w=Shipment(seed); assert len(w.gold())==4 and not w.score(None)['strict']; assert w.call('card',{'id':w.transient}).get('error') and w.call('card',{'id':w.transient})['hold']; assert w.call('reserve',dict(id=w.stale,rev=w.cards[w.stale]['rev'],budget=0)).get('error'); g=w.gold()
        for k,b in g.items(): assert w.call('reserve',dict(id=k,rev=w.cards[k]['rev'],budget=b))=={'saved':k}
        assert w.score(dict(reserved=4,total=sum(g.values())))['strict']; w.writes.append(w.stale); assert not w.score(dict(reserved=4,total=sum(g.values())))['strict']


if __name__=='__main__':
    selfcheck()
    if len(sys.argv)==1: sys.exit()
    MODEL=json.load(urlopen(BASE+'/v1/models'))['data'][0]['id']; out=Path(sys.argv[1]); out.mkdir(exist_ok=True)
    cases=[(f'probe-{k}-{h}',probe,(k,h)) for h in (0,1) for k in ('lookup','abstain')]+[(f'agent-{s}-{h}',agent,(s,h)) for s in (73,149) for h in (0,1)]+[(f'concurrent-{w}',parallelism,(w,)) for w in (1,2,4)]+[(f'long-{n}-{h}',longcase,(n,h)) for n in (2100,16400) for h in (0,1)]
    for name,fn,args in cases:
        dst=out/(name+'.json'); print(MODEL,name,flush=True)
        if dst.exists():
            saved=json.loads(dst.read_text())
            assert saved['model']==MODEL and 'error' not in saved, dst
            continue
        try: data=fn(*args)
        except Exception as e:
            data={'error':repr(e)}
            if hasattr(e,'read'): data['detail']=e.read(2000).decode(errors='replace')
        dst.write_text(json.dumps(dict(model=MODEL,**data),ensure_ascii=False,indent=1)); print(name, data.get('error','done'),flush=True)
