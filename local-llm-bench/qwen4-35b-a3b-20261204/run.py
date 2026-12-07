"""pi 1.7.0 / OMP로 기존 Inkling 벤치(3과제×3회)를 M5 Pro Splash 앱(:8000)에서 실행.
usage: SPLASH_API_KEY=... run.py <reps> <label>
"""
import json, os, shutil, subprocess as sp, sys, tempfile, time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'bonsai-inkling-agent' / 'omp-coding'))
from cases import CASES

HOST = 'user@m5pro'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12', '-o', 'ServerAliveInterval=30']
BASE = 'http://127.0.0.1:18198/v1'
CTX, OUT = 131072, 32768


def fetch_json(url, key):
    req = Request(url, headers={'Authorization': f'Bearer {key}'})
    with urlopen(req, timeout=15) as r:
        return json.load(r)


def profiles(tmp, wire, key):
    pi = tmp / 'pi'; pi.mkdir(exist_ok=True)
    (pi / 'models.json').write_text(json.dumps({'providers': {'splash': {
        'baseUrl': BASE, 'api': 'openai-completions', 'apiKey': key,
        'models': [{'id': wire, 'contextWindow': CTX, 'maxTokens': OUT, 'reasoning': True, 'input': ['text']}]
    }}}))
    omp = tmp / 'omp'; omp.mkdir(exist_ok=True)
    (omp / 'models.yml').write_text(f'''providers:
  splash:
    baseUrl: {BASE}
    api: openai-completions
    apiKey: {key}
    models:
      - id: {wire}
        contextWindow: {CTX}
        maxTokens: {OUT}
        input: [text]
        reasoning: true
        thinking:
          mode: effort
          efforts: [low, high, xhigh]
''')
    return pi, omp


def bench(label, wire, key, result, tmp, reps):
    pi_dir, omp_dir = profiles(tmp, wire, key)
    ident = fetch_json(BASE + '/models', key)
    assert ident['data'][0]['id'] == wire, ident
    for rep in range(1, reps + 1):
        for harness in ('pi', 'omp'):
            for case, (prompt, initial) in CASES.items():
                name = f'{harness}-{label}-r{rep}-{case}'
                work = tmp / name; out = result / name
                work.mkdir(); out.mkdir()
                for f, s in initial.items():
                    (work / f).write_text(s)
                (out / 'prompt.txt').write_text(prompt)
                (out / 'identity.json').write_text(json.dumps(ident))
                if harness == 'pi':
                    env = dict(os.environ, PI_OFFLINE='1')
                    cmd = ['pi', '-p', '--mode', 'json', '--agent-dir', str(pi_dir), '--model', 'splash/' + wire,
                           '--thinking', 'high', '--no-session', '--no-extensions', '--no-skills',
                           '--no-context-files', '--no-prompt-templates', '--no-mcp', '--offline', '--no-approve', prompt]
                else:
                    env = dict(os.environ, PI_CODING_AGENT_DIR=str(omp_dir))
                    cmd = ['omp', '-p', '--mode', 'json', '--cwd', str(work), '--model', 'splash/' + wire,
                           '--thinking=high', '--offline', '--no-prewalk', '--no-title', '--no-session',
                           '--max-time=25m', '--tools=read,write,edit,bash,grep,glob', prompt]
                print('BEGIN', name, flush=True)
                start = time.monotonic()
                with (out / 'events.jsonl').open('w') as ev, (out / 'stderr.log').open('w') as err:
                    try:
                        rc = sp.run(cmd, env=env, cwd=work, stdout=ev, stderr=err, timeout=1560).returncode
                    except sp.TimeoutExpired:
                        rc = 124
                meta = {
                    'rc': rc, 'seconds': round(time.monotonic() - start, 2), 'harness': harness, 'model': wire,
                    'initial_untouched': {f: (work / f).exists() and (work / f).read_text() == s for f, s in initial.items()}
                }
                (out / 'run.json').write_text(json.dumps(meta, indent=1))
                shutil.copytree(work, out / 'workspace', ignore=shutil.ignore_patterns('__pycache__', '.git', '.omp', '.pi'))
                print('FINISH', name, meta, flush=True)
                if not (out / 'events.jsonl').stat().st_size:
                    raise RuntimeError((out / 'stderr.log').read_text()[-2000:])


def main(reps, label, key):
    result = ROOT / 'runs' / time.strftime('%Y%m%d-%H%M%S')
    result.mkdir(parents=True)
    tmp = Path(tempfile.mkdtemp(prefix='qwen4-bench-'))
    print('RESULT', result, flush=True)
    ssh = sp.Popen(SSH + ['-N', '-o', 'ExitOnForwardFailure=yes', '-L', '127.0.0.1:18198:127.0.0.1:8000', HOST])
    try:
        for _ in range(30):
            try:
                ident = fetch_json(BASE + '/models', key)
                wire = ident['data'][0]['id']
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError('tunnel to Splash :8000 not ready')
        print('WIRE', wire, flush=True)
        (result / 'status-before.json').write_text(json.dumps(fetch_json('http://127.0.0.1:18198/status', key), indent=1))
        bench(label, wire, key, result, tmp, reps)
        (result / 'status-after.json').write_text(json.dumps(fetch_json('http://127.0.0.1:18198/status', key), indent=1))
    finally:
        if ssh.poll() is None:
            ssh.terminate()
            ssh.wait(timeout=10)
        shutil.rmtree(tmp, ignore_errors=True)
    print('COMPLETE', result, flush=True)


if __name__ == '__main__':
    main(int(sys.argv[1]), sys.argv[2], os.environ['SPLASH_API_KEY'])
