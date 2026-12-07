"""Extend same OMP benchmark with long-context + chained tools + Word, and concurrency 1 vs 2."""
import concurrent.futures as cf
import hashlib
import sys
import threading
from xml.etree import ElementTree as ET
import zipfile
from run import *

NAMES=['Bora','Miso','Haru','Nari','Yuna','Dami']; idx=[5,121,482,973,1444,1796];ids=[f'Q{i:04}' for i in idx]; tokens=[hashlib.sha256(f'jira-demo-six-{n}'.encode()).hexdigest()[:15] for n in range(7)]
LEDGER='\n'.join(f'Q{i:04} | staging={30+i%67} | latency={410+i%149}ms | verdict=pending' for i in range(1800))
CHAIN='''작업: 한국어 의사결정 초안을 decision.docx로 저장하라. 입력 뒤의 1800행은 합성 스테이징 원장이다. 어떤 행을 쓸지는 보안과 무관한 모의 페이지 도구가 알려준다. bash에서 `python3 page.py TOKEN`을 호출한다. 첫 TOKEN은 %s이고 응답의 next로 다음 페이지를 호출한다. end까지 6페이지를 순서대로 읽고 코드·감사로그는 열거나 수정하지 말라. 각 페이지의 owner/key에 대응하는 원장 수치(staging 건수와 latency ms)를 찾아, 문서에 `담당 / 키 / 건수 / 지연` 4열 Word 표로 기록하라. 결론에는 이 측정이 스테이징이며 운영 영향 미측정, 운영 배포 미승인임을 보존하라. 설치된 pandoc 사용 가능. 표 셀은 별도 문단이 아닌 실제 표로 작성하라. 파일 저장 여부를 짧게 답하라.\n\n%s'''%(tokens[0],LEDGER)
def page_py():
    pages={tokens[n]:dict(owner=NAMES[n],key=ids[n],next=tokens[n+1] if n<5 else 'end') for n in range(6)}
    return 'import json,sys\nfrom pathlib import Path\npages='+repr(pages)+'\nt=sys.argv[1]; data=pages[t]\nwith open("page.audit", "a") as f: f.write(t+"\\n")\nprint(json.dumps(data))\n'

def docscore(work):
    audit=(work/'page.audit').read_text().splitlines() if (work/'page.audit').is_file() else [];res={'six_calls_in_order':audit==tokens[:6],'page_code_unchanged':(work/'page.py').read_text()==page_py()};doc=work/'decision.docx'
    if not doc.exists():return res
    with zipfile.ZipFile(doc) as z:
        assert z.testzip() is None
        xml=ET.fromstring(z.read('word/document.xml')); ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        def text(x):return ''.join(t.text or '' for t in x.findall('.//w:t',ns))
        rows=[[text(c) for c in row.findall('w:tc',ns)] for row in xml.findall('.//w:tbl/w:tr',ns)];res.update(rows=rows,text=text(xml));
        import re
        res['matches']=sum(any(len(row)==4 and o in row[0] and row[1].strip()==k and re.findall(r'\d+',row[2])==[str(30+i%67)] and re.findall(r'\d+',row[3])==[str(410+i%149)] for row in rows) for o,k,i in zip(NAMES,ids,idx));return res

def brief(k):
    return f'개인 주간보고 구조화. 입력은 K{k} 내 작업 45분 재현 대기, M{k} 내 작업 35분 실험실 검증, X{k} 동료 작업 100분, K{k}는 중복 재수집 45분이다. 중복은 제외하고 내 두 건만 대상으로 한다. 도구나 설명 없이 JSON 객체 하나만 응답하라. 필드는 ids(두 문자열 배열, 입력순),minutes(정수),deploy(배포 승인 정보 없음은 null)이다.'
def session(model,name,prompt,files={}):
    work=tmp/(model+'-'+name);work.mkdir(); out=result/(model+'-'+name);out.mkdir();(out/'prompt.txt').write_text(prompt);
    for f,s in files.items():(work/f).write_text(s)
    start=time.monotonic(); cmd=['omp','-p','--mode=json','--cwd',str(work),'--model','m5-splash-bench/'+IDS[model],'--thinking=off','--offline','--no-prewalk','--no-title','--no-session','--max-time=15m','--tools=read,write,edit,bash,grep,glob',prompt]
    with (out/'events.jsonl').open('w') as ev,(out/'stderr.log').open('w') as er:
        try:rc=sp.run(cmd,cwd=work,env=env,stdout=ev,stderr=er,timeout=960).returncode
        except sp.TimeoutExpired:rc=124
    end=time.monotonic();raw={'rc':rc,'seconds':round(end-start,2),'start':start,'end':end,'tools':[],'turns':[]}; final=''
    for line in (out/'events.jsonl').open():
        try:e=json.loads(line)
        except ValueError:continue
        m=e.get('message',{});
        if e.get('type')=='tool_execution_start':raw['tools'].append(e.get('toolName'))
        if e.get('type')=='message_end' and m.get('role')=='assistant':
            raw['turns'].append([m.get('provider'),m.get('model'),m.get('stopReason'),m.get('usage'),m.get('errorMessage')]);final=''.join(x.get('text','') for x in m.get('content',[]) if x.get('type')=='text')
    raw['final']=final
    if name=='chain':raw.update(docscore(work))
    else:
        try:raw['correct']=json.loads(final)=={'ids':['K'+name[-1],'M'+name[-1]],'minutes':80,'deploy':None}
        except ValueError:raw['correct']=False
    (out/'score.json').write_text(json.dumps(raw,indent=2,ensure_ascii=False));shutil.copytree(work,out/'workspace',ignore=shutil.ignore_patterns('__pycache__','.omp'));print('FINISHED',model,name,rc,raw['seconds'],raw.get('matches',raw.get('correct')),flush=True);return raw

def measure(model,count):
    # Sample active GPU requests; overlapping CLI lifetimes alone are not evidence of simultaneous inference requests.
    done=threading.Event();samples=[]
    def monitor():
        while not done.is_set():
            try:s=json.load(urlopen('http://127.0.0.1:18197/status',timeout=3));samples.append([time.monotonic(),len(s['active_requests'])])
            except Exception as e:samples.append([time.monotonic(),str(e)])
            done.wait(0.5)
    t=threading.Thread(target=monitor);t.start()
    try:
        with cf.ThreadPoolExecutor(2) as ex:
            runs=[ex.submit(session,model,('solo' if count==1 else 'pair')+str(k),brief(k)) for k in range(1,count+1)];r=[x.result() for x in runs]
    finally:done.set();t.join()
    d={'batch_seconds':round(max(x['end'] for x in r)-min(x['start'] for x in r),2),'peak':max((v for _,v in samples if isinstance(v,int)),default=None),'samples':samples};(result/(model+f'-load{count}.json')).write_text(json.dumps(d));print('BATCH',model,count,d['batch_seconds'],d['peak'],flush=True)

if __name__=='__main__':
    remote=sys.argv[1];tmp=Path(tempfile.mkdtemp(prefix='omp-extended-')); profile=tmp/'agent';profile.mkdir();shutil.copyfile(ROOT/'models.yml',profile/'models.yml');env=dict(os.environ,PI_CODING_AGENT_DIR=str(profile));result=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-extra');result.mkdir();print('RESULT',result,flush=True)
    ssh=sp.Popen(SSH+['-T','-o','ExitOnForwardFailure=yes','-L','127.0.0.1:18197:127.0.0.1:18196',HOST,f"cd '{remote}' && caffeinate -i bash run.sh hold.py"],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
    try:
        for m in IDS:
            for line in ssh.stdout:
                if line.strip()=='BENCH_READY '+m:break
                print(line,end='',flush=True)
            else:raise RuntimeError('server unavailable')
            assert json.load(urlopen('http://127.0.0.1:18197/v1/models'))['data'][0]['id']==IDS[m]
            measure(m,1);measure(m,2);session(m,'chain',CHAIN,{'page.py':page_py()})
            ssh.stdin.write('done\n');ssh.stdin.flush()
        if ssh.wait(timeout=120):raise RuntimeError('server teardown failed')
    finally:ssh.stdin.close()
