"""Summarize stored JSON only. Never call a model or treat its prose as a score."""
import json
from pathlib import Path
from statistics import median

ROOT=Path(__file__).resolve().parent

def read(model,name):
    path=ROOT/model/(name+'.json');return json.loads(path.read_text())


def journal_review(d):
    # Rebuild gold from the actual tool returns, not the seed or the submitted receipt.
    latest = {}
    for turn in d['trace']:
        for response in turn['results']:
            for row in response.get('events', []):
                if row['rev'] > latest.get(row['lot'], {}).get('rev', 0):
                    latest[row['lot']] = row
    if d['seen'] == d['pages']:
        live = [v for v in latest.values() if not v['void']]
        for region in ('north','west','east'):
            assert sum(v['units'] for v in live if v['region']==region) == d['gold'][region]
        assert len(live) == d['gold']['live']
    if d['posts']:
        print('POST_MINUS_GOLD',{k:d['posts'][0][k]-d['gold'][k] for k in ('north','west','east','live')})


def analyze(m):
    print('\n###',m)
    for h in (0,1):
        print('PROBES',h,[(k,read(m,f'probe-{k}-{h}')['ok']) for k in ('lookup','abstain')])
        for seed in (73,149):
            d=read(m,f'agent-{seed}-{h}');print('SHIP',seed,h,d['points'],d['strict'],d['calls'],d['turns'],d['errors'],d['expected'],d['flags'],'final',d['trace'][-1]['message'].get('content'))
        for n in (2100,16400):
            d=read(m,f'long-{n}-{h}')
            if 'error' in d:
                assert json.loads(d['detail'])['error']['code']=='context_length_exceeded', d
                print('LONG',n,h,'context_length_exceeded');continue
            u=d['usage'];print('LONG',n,h,sum(d['matches'].values()),u['prompt_tokens'],round(u['ttft'],2),u.get('prompt_tokens_details'),d['text'])
        d=read(m,f'dense-{h}');print('DENSE',h,sum(d['fields'].values()),d['usage']['prompt_tokens'],round(d['usage']['ttft'],2),d['text'])
        d=read(m,f'journal-{h}');print('JOURNAL',h,d['points'],d['strict'],d['seen'],d['at_first_post'],d['calls'],len(d['trace']),d['gold'],d['posts'],d['receipt'])
        journal_review(d)
    for w in (1,2,4):
        d=read(m,f'concurrent-{w}');rs=d['rows'];print('LOAD',w,round(d['tps'],1),round(median((r['completion_tokens']-1)/(r['seconds']-r['ttft']) for r in rs),1),round(d['ttft_median'],3),sum(r['valid'] for r in rs),[round(rs[i]['wave_seconds'],2) for i in (0,4)],[(r['finish'],r['completion_tokens']) for r in rs if not r['valid']]);

if __name__=='__main__':
    for m in ('bonsai','inkling'):analyze(m)
    for h in (0,1):
        for n in (2100,16400):
            import astra,hashlib
            sent=hashlib.sha256(astra.documents(n).encode()).hexdigest()
            for model in ('bonsai','inkling'):
                d=read(model,f'long-{n}-{h}')
                if 'error' not in d: assert d['sha256']==sent
        assert read('bonsai',f'dense-{h}')['sha256']==read('inkling',f'dense-{h}')['sha256']
