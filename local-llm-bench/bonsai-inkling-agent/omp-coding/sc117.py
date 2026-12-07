"""Use the already-loaded production model; no server or user config mutations."""
import json,os,tempfile,time,subprocess as sp
from pathlib import Path
from urllib.request import Request,urlopen
import extended as e
from run import ROOT,SSH,HOST,CASES
wire='local/SC117-Flash-Next-UD-IQ4_XS';base='http://m5pro.example.ts.net:8000'
key=sp.check_output(SSH+[HOST,'''p=$(lsof -tiTCP:8000 -sTCP:LISTEN|head -1); ps eww -p "$p" | tr ' ' '\\n' | sed -n 's/^SPLASH_API_KEY=//p' '''],text=True).strip();assert key
headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'}
def get(p):return json.load(urlopen(Request(base+p,headers=headers),timeout=15))
def speed():
    data={'model':wire,'messages':[{'role':'user','content':'List thirty distinct Kotlin standard-library functions, one per line.'}],'stream':True,'stream_options':{'include_usage':True},'max_tokens':256,'chat_template_kwargs':{'enable_thinking':False}}
    start=time.monotonic();first=None;usage={};chunks=0;end=None
    with urlopen(Request(base+'/v1/chat/completions',json.dumps(data).encode(),headers),timeout=120) as r:
        for line in r:
            if not line.startswith(b'data:') or line.strip()==b'data: [DONE]':continue
            d=json.loads(line[5:]);usage=d.get('usage') or usage
            for c in d.get('choices',[]):
                if c['delta'].get('content') or c['delta'].get('reasoning_content'):
                    end=time.monotonic();first=first or end;chunks+=1
    return {'usage':usage,'ttft':first-start,'output_span_s':end-first,'approx_decode_tps':round((usage['completion_tokens']-1)/(end-first),1),'chunks':chunks}
identity=get('/v1/models');assert identity['data'][0]['id']==wire
result=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-sc117');result.mkdir(); print('RESULT',result,flush=True);(result/'identity.json').write_text(json.dumps(identity)); print('SPEED',s:=speed(),flush=True);(result/'speed.json').write_text(json.dumps(s));e.result=result;e.IDS['sc117']=wire
with tempfile.TemporaryDirectory(prefix='sc117-agent-') as td:
    e.tmp=Path(td);profile=e.tmp/'profile';profile.mkdir();(profile/'models.yml').write_text(json.dumps({'providers':{'m5-splash-bench':{'baseUrl':base+'/v1','api':'openai-completions','auth':'none','models':[{'id':wire,'headers':headers,'contextWindow':262144,'maxTokens':8192,'reasoning':True,'input':['text']}]}}})); e.env=dict(os.environ,PI_CODING_AGENT_DIR=str(profile))
    for case,(prompt,initial) in {**CASES,'chain':(e.CHAIN,{'page.py':e.page_py()})}.items():
        assert get('/v1/models')['data'][0]['id']==wire
        raw=e.session('sc117',case,prompt,initial);out=result/('sc117-'+case);work=out/'workspace';raw.pop('correct',None);raw['input_preserved']={f:(work/f).exists() and (work/f).read_text()==s for f,s in initial.items()};
        if case in ('repair','build'):
            cmd=['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)(deny file-write*)','/usr/bin/python3','-IB',str(ROOT/'grade.py'),case,str(work)];raw['grade']=json.loads(sp.check_output(cmd,text=True,timeout=15));print('GRADED',case,sum(x['pass_'] for x in raw['grade']['checks'].values()),flush=True)
        (out/'score.json').write_text(json.dumps(raw,indent=2,ensure_ascii=False))
