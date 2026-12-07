"""Matched direct Splash vs OMP tasks. Observe OMP's actual wire requests via loopback SSE forwarding."""
import http.client, http.server, threading, hashlib, sys, re, shlex
from urllib.request import Request
from run import *
from extended import brief
from cases import FIX,REPAIR,PUBLIC_REPAIR
import grade

CODE=FIX.split('공개 예제를 실행하라.')[1].split('기존 API')[0]+'\n기존 worklog.py:\n'+REPAIR+'\n공개 예제:\n'+PUBLIC_REPAIR+'\n도구나 파일 작업 없이 수정된 worklog.py 전체 소스만 출력하라. 설명과 코드 펜스 금지.'
CHAIN='모의 원장이다. bash 도구로 `python3 page.py start`를 실행하고 출력 next를 사용해 end까지 진행하라. 소스·파일 읽기 금지. 각 페이지를 반드시 호출하라. 답은 JSON 객체 {"ids":[페이지의 id들 순서대로],"minutes":합계}만 출력하라.'
PAGE="""import json,sys
p={'start':('a1',23,'mint7'),'mint7':('b9',41,'blue8'),'blue8':('c4',22,'end')};t=sys.argv[1];i,m,n=p[t];open('audit','a').write(t+'\\n');print(json.dumps(dict(id=i,minutes=m,next=n)))
"""
CASES2={'weekly':brief(1),'coding':CODE,'tools':CHAIN}
records=[]; last={}; active=None
class Proxy(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):self.forward()
    def do_GET(self):self.forward()
    def forward(self):
        raw=self.rfile.read(int(self.headers.get('Content-Length','0')));body=json.loads(raw) if raw else {};start=time.monotonic(); conn=http.client.HTTPConnection('127.0.0.1',18197,timeout=700); primary=active is not None and bool(body.get('tools')) and any(m['role']=='system' for m in body.get('messages',[])); settings={k:v for k,v in body.items() if k not in ('messages','tools','model')}
        if primary:
            last['settings']=settings;last['bash']=[t for t in body.get('tools',[]) if t['function']['name']=='bash']
        try:
            conn.request(self.command,self.path,raw or None,{'Content-Type':'application/json'});r=conn.getresponse();self.send_response(r.status);self.send_header('Content-Type',r.getheader('Content-Type','application/json'));self.send_header('Connection','close');self.end_headers()
            while chunk:=r.read1(65536):self.wfile.write(chunk);self.wfile.flush()
        except (ConnectionResetError,BrokenPipeError):pass
        finally:conn.close();records.append({'primary':primary,'path':self.path,'start':start,'end':time.monotonic(),'tools':len(body.get('tools',[])),'settings':settings if primary else {},'roles':[m['role'] for m in body.get('messages',[])]})

def score(case,answer,work):
    if case=='coding':
        (work/'worklog.py').write_text(answer);cmd=['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny file-write*)(deny network*)','/usr/bin/python3','-IB',str(ROOT/'grade.py'),'repair',str(work)];d=json.loads(sp.check_output(cmd,text=True,timeout=10));return sum(x['pass_'] for x in d['checks'].values()),10
    try:obj=json.loads(answer)
    except (TypeError,ValueError):obj=None
    if case=='weekly':return int(obj=={'ids':['K1','M1'],'minutes':80,'deploy':None}),1
    return int(obj=={'ids':['a1','b9','c4'],'minutes':86})+int((work/'audit').exists() and (work/'audit').read_text().splitlines()==['start','mint7','blue8']),2

def omp_call(work,out,wire,prompt):
    global active;records.clear();active=prompt;start=time.monotonic();cmd=['omp','-p','--mode=json','--cwd',str(work),'--model','m5-splash-bench/'+wire,'--thinking=off','--offline','--no-prewalk','--no-title','--no-session','--max-time=7m','--tools=read,write,edit,bash,grep,glob',prompt];turns=[];answer=''
    with (out/'events.jsonl').open('w') as f,(out/'stderr.log').open('w') as err:rc=sp.run(cmd,env=env,cwd=work,stdout=f,stderr=err,timeout=480).returncode
    end=time.monotonic();active=None
    for line in (out/'events.jsonl').open():
        try:e=json.loads(line)
        except ValueError:continue
        m=e.get('message',{});
        if e.get('type')=='message_end' and m.get('role')=='assistant':
            assert m.get('model')==wire,m;u=m.get('usage',{});turns.append({'in':u.get('input',0)+u.get('cacheRead',0),'out':u.get('output',0),'reason':u.get('reasoningTokens',0),'stop':m.get('stopReason')});answer=''.join(x.get('text','') for x in m.get('content',[]) if x.get('type')=='text')
    p=[r for r in records if r['primary']];assert p and last.get('settings') is not None,(rc,records);return answer,{'seconds':end-start,'primary_wire_seconds':sum(r['end']-r['start'] for r in p),'traffic':list(records),'turns':turns,'rc':rc}

def direct(work,wire,prompt,case):
    turns=[];start=time.monotonic();messages=[dict(role='user',content=prompt)];wiretime=0
    for i in range(10):
        # Preserve OMP's sampling, reasoning, and output-limit knobs. Read SSE usage and assembled tool calls.
        body=dict(last['settings'],model=wire,messages=messages,stream=True,stream_options={'include_usage':True});
        if case=='tools':body['tools']=last['bash']
        else:body.pop('tool_choice',None)
        begin=time.monotonic();req=Request('http://127.0.0.1:18197/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json'});answer='';calls={};usage={};stop=None;reason=''
        with urlopen(req,timeout=480) as res:
            for line in res:
                if not line.startswith(b'data:') or line.strip()==b'data: [DONE]':continue
                d=json.loads(line[5:]);assert d['model']==wire;usage=d.get('usage') or usage
                for c in d.get('choices',[]):
                    delta=c.get('delta',{});answer+=delta.get('content') or '';reason+=delta.get('reasoning_content') or '';stop=c.get('finish_reason') or stop
                    for t in delta.get('tool_calls',[]):
                        entry=calls.setdefault(t.get('index',0),{'id':'','type':'function','function':{'name':'','arguments':''}}); entry['id']+=t.get('id') or '';f=t.get('function',{});entry['function']['name']+=f.get('name') or '';entry['function']['arguments']+=f.get('arguments') or ''
        wiretime+=time.monotonic()-begin;turns.append({'in':usage.get('prompt_tokens',0),'out':usage.get('completion_tokens',0),'reason':(usage.get('completion_tokens_details') or {}).get('reasoning_tokens',0),'stop':stop});
        if not calls:break
        msg=dict(role='assistant',content=answer or None,tool_calls=list(calls.values()));
        if reason:msg['reasoning_content']=reason
        messages.append(msg)
        for t in calls.values():
            f=t['function'];cmd=json.loads(f['arguments']).get('command','');a=shlex.split(cmd);text='Expected python3 page.py TOKEN';
            if f['name']=='bash' and len(a)==3 and a[:2]==['python3','page.py'] and re.fullmatch('[a-z0-9]+',a[2]):
                pr=sp.run(a,cwd=work,text=True,capture_output=True,timeout=5);text=pr.stdout+pr.stderr
            messages.append(dict(role='tool',tool_call_id=t['id'],content=text))
    return answer,{'seconds':time.monotonic()-start,'primary_wire_seconds':wiretime,'turns':turns,'wire_settings':last['settings']}

if __name__=='__main__':
    remote=sys.argv[1];tmp=Path(tempfile.mkdtemp(prefix='omp-pair-'));profile=tmp/'agent';profile.mkdir();(profile/'models.yml').write_text((ROOT/'models.yml').read_text().replace(':18197/',':18198/'));env=dict(os.environ,PI_CODING_AGENT_DIR=str(profile));result=ROOT/'runs'/(sys.argv[2] if len(sys.argv)>2 else time.strftime('%Y%m%d-%H%M%S-paired'));result.mkdir(exist_ok=True);print('RESULT',result,flush=True)
    if 'CODING_CAP' in os.environ:
        cap=int(os.environ['CODING_CAP']);assert cap>0
        cfg=profile/'models.yml';cfg.write_text(cfg.read_text().replace('maxTokens: 8192',f'maxTokens: {cap}'))
        CASES2={'coding':CODE}
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',18198),Proxy);threading.Thread(target=srv.serve_forever,daemon=True).start(); ssh=sp.Popen(SSH+['-T','-o','ExitOnForwardFailure=yes','-L','127.0.0.1:18197:127.0.0.1:18196',HOST,f"cd '{remote}' && caffeinate -i bash run.sh hold.py"],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
    try:
        for model,wire in IDS.items():
            for line in ssh.stdout:
                if line.strip()=='BENCH_READY '+model:break
                print(line,end='',flush=True)
            else:raise RuntimeError('server unavailable')
            assert json.load(urlopen('http://127.0.0.1:18197/v1/models'))['data'][0]['id']==wire
            for case,prompt in CASES2.items():
                for rep,order in enumerate([['omp','direct'],['direct','omp']]):
                    for arm in order:
                        name=f'{model}-{case}-{rep}-{arm}';work=tmp/name;out=result/name
                        if (out/'score.json').exists():continue
                        if out.exists():out.rename(result/('interrupted-'+name+'-'+str(time.time_ns())))
                        work.mkdir();out.mkdir();(out/'prompt.txt').write_text(prompt)
                        if case=='tools':(work/'page.py').write_text(PAGE)
                        ans,data=omp_call(work,out,wire,prompt) if arm=='omp' else direct(work,wire,prompt,case);points,total=score(case,ans,work);data.update(model=wire,case=case,rep=rep,arm=arm,points=points,total=total,answer=ans,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest());(out/'score.json').write_text(json.dumps(data,indent=2,ensure_ascii=False));print('SCORE',name,points,total,round(data['seconds'],2),flush=True)
            ssh.stdin.write('done\n');ssh.stdin.flush()
        if ssh.wait(timeout=120):raise RuntimeError('cleanup failed')
    finally:ssh.stdin.close();srv.shutdown()
