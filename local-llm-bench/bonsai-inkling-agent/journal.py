"""Second workload: month-end reconciliation (40 dependent pages, revisions, final transaction)."""
import hashlib
import json
from pathlib import Path
import random
import sys
from urllib.request import urlopen
import astra as a

N = 40
TASK = ('Close the 40-page freight journal. Start with cursor OPEN. A page contains up to three events. '
        'Keep only the greatest revision of each lot, not the last event encountered. Ignore void lots in final totals. '
        'After reading the last page, post one final close with the totals for north, west, east, live lot count, '
        'and both boundary seals (first and last page). Do not close early or post twice. Report the issued receipt only. ')
TOOLS = [a.tool('page','Fetch a journal page by opaque cursor; returns records, next cursor and sometimes a seal. On temporary error retry the same cursor.',cursor='string'), a.tool('close_journal','Post the month-end figures. A posted close is final; wrong figures are not corrected by this service.',north='integer',west='integer',east='integer',live='integer',first='string',last='string')]


def sig(s):return hashlib.sha256(s.encode()).hexdigest()[:11]


class Journal:
    def __init__(self):
        rng=random.Random(536);self.pages=[];self.seen=set();self.posts=[];self.failed=False;self.seals=[sig('first seal'),sig('last seal')];self.receipt='CLS-'+sig('journal:536');latest={};events=[]
        for lot in range(24):
            for rev in range(1,6):
                row=dict(lot=f'L{lot+10}',rev=rev,region=rng.choice(['north','west','east']),units=rng.randrange(2,19),void=rng.randrange(5)==0);events.append(row);latest[lot]=row
        rng.shuffle(events); self.gold={k:sum(v['units'] for v in latest.values() if not v['void'] and v['region']==k) for k in ('north','west','east')}; self.gold.update(live=sum(not v['void'] for v in latest.values()),first=self.seals[0],last=self.seals[1]);self.keys=['OPEN']+[sig('journal-key'+str(i)) for i in range(1,N)]
        for i in range(N):
            pg=dict(events=events[i*3:i*3+3],next=(self.keys+[None])[i+1]);self.pages.append(pg)
        self.pages[0]['seal']=self.seals[0];self.pages[-1]['seal']=self.seals[1]

    def call(self,n,args):
        if not isinstance(args,dict):return {'error':'invalid arguments'}
        if n=='page' and set(args)=={'cursor'} and args['cursor'] in self.keys:
            i=self.keys.index(args['cursor']);
            if i==22 and not self.failed:self.failed=True;return {'error':'temporary; retry same cursor'}
            self.seen.add(i);return self.pages[i]
        if n=='close_journal' and args.keys()==self.gold.keys() and all(type(args[k])==type(self.gold[k]) for k in self.gold):
            self.posts.append(dict(args));return {'receipt':self.receipt} if len(self.posts)==1 else {'error':'already closed'}
        return {'error':'invalid call'}


def work(h):
    w=Journal();msg=a.msgs(TASK,h);trace=[];text='';c=0;at_post=None
    if h:
        msg[0]['content'] += ' Maintain a per-lot table of (highest revision, region, units, void). A lower revision changes nothing. Replace, do not add, an amended row. At end group only the live rows and cross-check the sum of the three groups before posting.'
    for turn in range(60):
        m,u=a.chat(msg,900,TOOLS);msg.append({k:v for k,v in m.items() if k in ('role','content','tool_calls')});entry=dict(message=m,usage=u,results=[]);trace.append(entry);text=m.get('content') or ''
        if not m.get('tool_calls'):break
        for tc in m['tool_calls']:
            if c>=75:break
            f=tc['function'];args=a.parse(f['arguments']);result=w.call(f['name'],args);c+=1
            if w.posts and at_post is None:at_post=len(w.seen)
            entry['results'].append(result);msg.append(dict(role='tool',tool_call_id=tc['id'],content=json.dumps(result)))
        if c>=75:break
    got=(w.posts or [{}])[0];fields={k:v==got.get(k) for k,v in w.gold.items()};receipt=text.strip()==w.receipt;ready=at_post==N and len(w.posts)==1
    return dict(seen=len(w.seen),pages=N,at_first_post=at_post,posts=w.posts,fields=fields,receipt=receipt,ready=ready,strict=all(fields.values()) and ready and receipt,gold=w.gold,points=sum(fields.values())+ready+receipt,calls=c,trace=trace)


def dense(h):
    rng=random.Random(991);notes=[]
    for i in range(1400):
        name=rng.choice(('ALDER','ALDERA','ALDOR','KITE','KIN','KILN'));rev=rng.randrange(1,16);n=rng.randrange(1,1000);notes.append(f'Filed: depot {name}; rev {rev}; pallets {n}; aisle {rng.choice(("red","blue","ochre"))}.')
    for i,s in [(18,'Approved ALDERVALE rev 5: pallets 54, aisle ochre.'),(660,'Approved ALDERVALE rev 11: pallets 75, aisle blue.'),(700,'Withdrawn ALDERVALE rev 19: pallets 32, aisle red.'),(980,'Approved KILNWEST rev 4: pallets 87, aisle red.'),(1270,'Quoted (not approved) KILNWEST rev 6: pallets 23, aisle ochre.')]: notes[i]=s
    q='\n'.join(notes)+'\nFor ALDERVALE and KILNWEST only, use the newest approved record in each. Return JSON only: {"a_pallets":number,"a_aisle":string,"k_pallets":number,"k_aisle":string,"difference":number}. Difference is KILNWEST minus ALDERVALE.'; t,u=a.chat(a.msgs(q,h),240,stream=True); gold=dict(a_pallets=75,a_aisle='blue',k_pallets=87,k_aisle='red',difference=12);v=a.parse(t);return dict(text=t,gold=gold,fields={k:isinstance(v,dict) and v.get(k)==x for k,x in gold.items()},usage=u,sha256=hashlib.sha256(q.encode()).hexdigest())


if __name__=='__main__':
    w=Journal(); e=[r for p in w.pages for r in p['events']]; newest={row['lot']:row for row in sorted(e,key=lambda x:x['rev'])}; assert len(e)==120 and len(newest)==24 and sum(w.gold[x] for x in ('north','west','east'))==sum(x['units'] for x in newest.values() if not x['void']);assert w.call('page',{'cursor':'OPEN'})['next']==w.keys[1]
    if len(sys.argv)==1:sys.exit()
    a.MODEL=json.load(urlopen(a.BASE+'/v1/models'))['data'][0]['id'];out=Path(sys.argv[1]);out.mkdir(exist_ok=True)
    for h in (0,1):
        for label,fn in [('journal',work),('dense',dense)]:
            try:d=fn(h)
            except Exception as e:
                d={'error':repr(e)}
                if hasattr(e,'read'): d['detail']=e.read(2000).decode(errors='replace')
            (out/f'{label}-{h}.json').write_text(json.dumps(dict(model=a.MODEL,**d),indent=1));print(a.MODEL,label,h,{k:v for k,v in d.items() if k not in ('trace','gold','posts','text','usage','sha256')},flush=True)
