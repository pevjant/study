"""pi 1.7.0 / OMP로 같은 3과제를 실행. 모델은 M5 Pro의 Splash 엔진(serve.sh)이 :18196에 띄우고 SSH 터널(:18197)로 접근.
usage: run.py <reps> adapted base   (나열 순서대로 모델 교체)
"""
import json, os, shutil, subprocess as sp, sys, tempfile, time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'bonsai-inkling-agent' / 'omp-coding'))
from cases import CASES  # 기존 벤치와 동일한 프롬프트·초기 파일

HOST = 'user@m5pro.example.ts.net'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12', '-o', 'ServerAliveInterval=30', '-i', str(Path.home() / '.ssh/id_herdr')]
BASE = 'http://127.0.0.1:18197/v1'
CTX, OUT = 131072, 32768  # 어댑터 카드 평가 조건(131k 컨텍스트, 턴당 32k 출력)


def profiles(tmp, wire):
    pi = tmp / 'pi'; pi.mkdir(exist_ok=True)
    (pi / 'models.json').write_text(json.dumps({'providers': {'splash': {'baseUrl': BASE, 'api': 'openai-completions', 'apiKey': 'none',
        'models': [{'id': wire, 'contextWindow': CTX, 'maxTokens': OUT, 'reasoning': True, 'input': ['text']}]}}}))
    omp = tmp / 'omp'; omp.mkdir(exist_ok=True)
    (omp / 'models.yml').write_text(f'''providers:
  splash:
    baseUrl: {BASE}
    api: openai-completions
    auth: none
    models:
      - id: {wire}
        contextWindow: {CTX}
        maxTokens: {OUT}
        input: [text]
        reasoning: true
        thinking:
          mode: effort
          efforts: [low, medium, high]
''')
    return pi, omp


def bench(label, wire, result, tmp, reps):
    pi_dir, omp_dir = profiles(tmp, wire)
    ident = json.load(urlopen(BASE + '/models', timeout=10)); assert ident['data'][0]['id'] == wire, ident
    for rep in range(1, reps + 1):
        for harness in ('pi', 'omp'):
            for case, (prompt, initial) in CASES.items():
                name = f'{harness}-{label}-r{rep}-{case}'; work = tmp / name; out = result / name
                work.mkdir(); out.mkdir()
                for f, s in initial.items(): (work / f).write_text(s)
                (out / 'prompt.txt').write_text(prompt); (out / 'identity.json').write_text(json.dumps(ident))
                if harness == 'pi':
                    env = dict(os.environ, PI_OFFLINE='1')
                    cmd = ['pi', '-p', '--mode', 'json', '--agent-dir', str(pi_dir), '--model', 'splash/' + wire, '--thinking', 'high',
                           '--no-session', '--no-extensions', '--no-skills', '--no-context-files', '--no-prompt-templates', '--no-mcp', '--offline', '--no-approve', prompt]
                else:
                    env = dict(os.environ, PI_CODING_AGENT_DIR=str(omp_dir))
                    cmd = ['omp', '-p', '--mode', 'json', '--cwd', str(work), '--model', 'splash/' + wire, '--thinking=high', '--offline',
                           '--no-prewalk', '--no-title', '--no-session', '--max-time=25m', '--tools=read,write,edit,bash,grep,glob', prompt]
                print('BEGIN', name, flush=True); start = time.monotonic()
                with (out / 'events.jsonl').open('w') as ev, (out / 'stderr.log').open('w') as err:
                    try: rc = sp.run(cmd, env=env, cwd=work, stdout=ev, stderr=err, timeout=1560).returncode
                    except sp.TimeoutExpired: rc = 124
                meta = {'rc': rc, 'seconds': round(time.monotonic() - start, 2), 'harness': harness, 'model': wire,
                        'initial_untouched': {f: (work / f).exists() and (work / f).read_text() == s for f, s in initial.items()}}
                (out / 'run.json').write_text(json.dumps(meta, indent=1))
                shutil.copytree(work, out / 'workspace', ignore=shutil.ignore_patterns('__pycache__', '.git', '.omp', '.pi'))
                print('FINISH', name, meta, flush=True)
                if not (out / 'events.jsonl').stat().st_size: raise RuntimeError((out / 'stderr.log').read_text()[-2000:])


def main(reps, labels):
    result = ROOT / 'runs' / time.strftime('%Y%m%d-%H%M%S'); result.mkdir(parents=True)
    tmp = Path(tempfile.mkdtemp(prefix='inkling-pi-')); print('RESULT', result, flush=True)
    remote = sp.check_output(SSH + [HOST, 'mktemp -d "$HOME/Models/inkling-pi-bench.XXXXXX"'], text=True).strip()
    sp.run(['scp', '-q', '-i', str(Path.home() / '.ssh/id_herdr'), str(ROOT / 'serve.sh'), HOST + ':' + remote + '/'], check=True)
    for label in labels:
        ssh = sp.Popen(SSH + ['-T', '-o', 'ExitOnForwardFailure=yes', '-L', '127.0.0.1:18197:127.0.0.1:18196', HOST,
                              f"cd '{remote}' && caffeinate -i bash serve.sh {label}"], stdin=sp.PIPE, stdout=sp.PIPE, text=True)
        try:
            for line in ssh.stdout:
                print('server', line.rstrip(), flush=True)
                if line.startswith('BENCH_READY '): wire = line.split()[1]; break
            else: raise RuntimeError(f'{label} not ready ({ssh.wait()})')
            bench(label, wire, result, tmp, reps)
            ssh.stdin.write('done\n'); ssh.stdin.flush(); ssh.wait(timeout=120)
        finally:
            if ssh.poll() is None: ssh.terminate()
    # 로그·json만 회수 후 원격 폴더 삭제 (*-runtime/prepared에 변환된 가중치 수십 GB가 생김)
    (result / 'server').mkdir()
    tar = sp.run(SSH + [HOST, f"cd '{remote}' && tar czf - *.log *.json && rm -rf '{remote}'"], stdout=sp.PIPE, check=True).stdout
    sp.run(['tar', 'xzf', '-', '-C', str(result / 'server')], input=tar, check=True)
    shutil.rmtree(tmp); print('COMPLETE', result, flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]), sys.argv[2:])
