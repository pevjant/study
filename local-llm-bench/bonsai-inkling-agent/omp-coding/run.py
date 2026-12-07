"""Sequential real OMP print sessions. One fresh checkout and session per (model, problem)."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time
from urllib.request import urlopen
from cases import CASES

ROOT=Path(__file__).resolve().parent
HOST='user@m5pro.example.ts.net'
KEY=str(Path.home()/'.ssh/id_herdr')
SSH=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=12','-o','ServerAliveInterval=30','-i',KEY]
IDS={'bonsai':'prism-ml/Ternary-Bonsai-2.5-27B-GGUF:PQ2_0','inkling':'local/Inkling-2-Mini-UD-Q4_K_M'}


def run():
    result=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S'); result.mkdir(parents=True)
    tmp=Path(tempfile.mkdtemp(prefix='omp-code-'));profile=tmp/'agent';profile.mkdir();shutil.copyfile(ROOT/'models.yml',profile/'models.yml');env=dict(os.environ,PI_CODING_AGENT_DIR=str(profile));print('RESULT',result,flush=True)
    remote=sp.check_output(SSH+[HOST,'mktemp -d "$HOME/Models/omp-coding.XXXXXX"'],text=True).strip();print('REMOTE',remote,flush=True)
    sp.run(['scp','-q','-i',KEY,str(ROOT.parent/'run.sh'),str(ROOT/'hold.py'),HOST+':'+remote+'/'],check=True)
    ssh=sp.Popen(SSH+['-T','-o','ExitOnForwardFailure=yes','-L','127.0.0.1:18197:127.0.0.1:18196',HOST,f"cd '{remote}' && caffeinate -i bash run.sh hold.py"],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
    try:
        for model,wire in IDS.items():
            for line in ssh.stdout:
                if line.strip()=='BENCH_READY '+model:break
                print('server',line.rstrip(),flush=True)
            else: raise RuntimeError(f'{model} not ready ({ssh.wait()})')
            identity=json.load(urlopen('http://127.0.0.1:18197/v1/models',timeout=10));assert identity['data'][0]['id']==wire,identity
            for case,(prompt,initial) in CASES.items():
                name=model+'-'+case; work=tmp/name;out=result/name;work.mkdir();out.mkdir();(out/'prompt.txt').write_text(prompt);(out/'identity.json').write_text(json.dumps(identity));
                for f,s in initial.items():(work/f).write_text(s)
                with (out/'events.jsonl').open('w') as events,(out/'stderr.log').open('w') as err:
                    cmd=['omp','-p','--mode','json','--cwd',str(work),'--model','m5-splash-bench/'+wire,'--thinking=off','--offline','--no-prewalk','--no-title','--no-session','--max-time=12m','--tools=read,write,edit,bash,grep,glob',prompt]
                    start=time.monotonic();print('BEGIN',name,flush=True)
                    try:rc=sp.run(cmd,env=env,cwd=work,stdout=events,stderr=err,timeout=795).returncode
                    except sp.TimeoutExpired:rc=124
                elapsed=time.monotonic()-start; meta={'rc':rc,'seconds':round(elapsed,2),'initial_untouched':{f:(work/f).exists() and (work/f).read_text()==s for f,s in initial.items()},'profile':'isolated-default','model':wire}
                (out/'run.json').write_text(json.dumps(meta,indent=1));shutil.copytree(work,out/'workspace',ignore=shutil.ignore_patterns('__pycache__','.git','.omp'));print('FINISH',name,meta,flush=True)
                if not (out/'events.jsonl').stat().st_size or (rc and elapsed<8):raise RuntimeError((out/'stderr.log').read_text()[-2000:])
            ssh.stdin.write('done\n');ssh.stdin.flush()
        if ssh.wait(timeout=120):raise RuntimeError('remote teardown failed')
    finally:
        ssh.stdin.close()
        if ssh.poll() is None: ssh.terminate()
    print('COMPLETE',result,flush=True)

if __name__=='__main__':run()
