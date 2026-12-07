"""Decision replay: identical observed evidence, no prior close or feedback, no new external tools."""
import json
from pathlib import Path
import sys
from urllib.request import urlopen
import astra as a
import journal as j

BASEPOST=a.post

def replay(h,cap):
    d=json.loads(Path('evidence.json').read_text()); messages=a.msgs(j.TASK,h)
    if h: messages[0]['content']+=' Keep an explicit highest-revision row for each lot. List the live rows by region, check subtotals and count, then call close_journal once.'
    retrieved=set()
    for step in d['trace']:
        m=step['message']; calls=m.get('tool_calls') or []
        if not calls or any(c['function']['name']=='close_journal' for c in calls):break
        messages.append({k:v for k,v in m.items() if k in ('role','content','tool_calls')})
        for c,r in zip(calls,step['results']):
            messages.append({'role':'tool','tool_call_id':c['id'],'content':json.dumps(r)})
            if 'events' in r:retrieved.add(c['function']['arguments'])
    assert len(retrieved)==40 and len(messages)>80
    m,u=a.chat(messages,cap,j.TOOLS); gold=d['gold']; actions=[c['function'] for c in (m.get('tool_calls') or [])];args=a.parse(actions[0]['arguments']) if len(actions)==1 and actions[0]['name']=='close_journal' else None; fields={k:isinstance(args,dict) and args.get(k)==v for k,v in gold.items()};return dict(fields=fields,submitted=args,usage=u,gold=gold,message=m)

if __name__=='__main__':
    a.MODEL=json.load(urlopen(a.BASE+'/v1/models'))['data'][0]['id']; out=Path(sys.argv[1]);out.mkdir(exist_ok=True)
    # Outside the primary comparison. Same thinking switch and sampling; only output budget changes for base/hint replay.
    for h in (0,1):
        d=replay(h,8192);(out/f'replay-{h}.json').write_text(json.dumps(d,indent=1));print(a.MODEL,'replay',h,d['fields'],d['submitted'],d['usage'],flush=True)
    # Hold input and prompt fixed; force a 2048-token budget for the same dense-record question.
    def wide(path,body):
        if path=='/v1/chat/completions': body=dict(body,max_tokens=2048)
        return BASEPOST(path,body)
    a.post=wide
    d=j.dense(0);(out/'dense-wide.json').write_text(json.dumps(d,indent=1)); print(a.MODEL,'dense-wide',d['fields'],d['usage'],flush=True)
