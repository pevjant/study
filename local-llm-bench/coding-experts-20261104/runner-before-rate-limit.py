"""One-shot local experiment. Never edits the production config or selects a winner."""
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = Path(r'C:\Users\me\Workspace\Strata')
DATA = Path(r'C:\Users\me\Workspace\Strata-data')
PRODUCTION = ROOT / 'strata-nvfp4.json'
MODEL_DIR = DATA / 'models' / 'coder-IQ1_M'
PACK = DATA / 'packs' / 'coder-iq1_m'
REVISION = '5348543e0147355ac9cbcb031184a3546350988e'
FILES = [
    ('Qwen3.8-Flash-Next-GSQ-RCO-IQ1_M-00001-of-00002.gguf', 29608446496, 'e11083ba855e7666b48ea3f2db6a9c3a20c18751a012cc24f948de91b7087fad'),
    ('Qwen3.8-Flash-Next-GSQ-RCO-IQ1_M-00002-of-00002.gguf', 28800138432, '316b46f3a2dbd68c900f43136ab9449f9dcc3725dfd8c794847c204bc161e113'),
]
START = dt.datetime.fromisoformat('2026-11-04T00:05:00+09:00')
END = dt.datetime.fromisoformat('2026-11-04T08:00:00+09:00')
TRAIN = [
    'Write a Python LRU cache with explicit eviction and explain invariants.',
    'Implement Kotlin Flow debounce search with cancellation and error propagation.',
    'Write TypeScript code for a bounded concurrent work queue with cancellation.',
    'Explain and implement a SQL transaction that avoids lost updates.',
    'Design Python tests for a URL parser and discuss ambiguous encodings.',
    'Implement a Kotlin repository with a mutex protecting updates.',
]
PERFORMANCE = [
    'Write a detailed Python implementation of an incremental UTF-8 log reader with rotation handling, errors and tests. Include the entire code.',
    'Write Kotlin code for a lifecycle-safe paginated data loader with cancellation, retry boundaries and tests. Include the entire code.',
    'Write TypeScript code for a dependency-aware job scheduler with cycle detection, concurrency limits and failure handling. Include the entire code.',
]


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2), encoding='utf-8')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def flag(config, key, value):
    args = config['args']
    if key in args:
        args[args.index(key) + 1] = str(value)
    else:
        args.extend([key, str(value)])


def profile_shape(path):
    with path.open('rb') as f:
        header = f.read(24)
    if len(header) != 24 or header[:4] != b'STRP':
        raise ValueError('Invalid expert profile header')
    _, layers, experts, _, count = struct.unpack('<5I', header[4:])
    if path.stat().st_size < 24 + 4 * count:
        raise ValueError('Truncated expert profile')
    return layers, experts


def in_window(now):
    return START <= now < END


def dependencies():
    import psutil
    import run_experiment as h
    import quality_tune as q
    h.psutil = psutil
    h.q = q
    h.TOPO = json.loads((OUT / 'topology.json').read_text())
    h.OTHER_CPUS = [i for core in h.TOPO['cores'] for i in core if i not in h.TOPO['vcache']['cpus']]
    return psutil, h, q


def download():
    import psutil
    save('download-process.json', {'pid': os.getpid(), 'created': psutil.Process().create_time()})
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    try:
        for name, size, expected in FILES:
            dest = MODEL_DIR / name
            if dest.exists():
                if dest.stat().st_size != size or digest(dest) != expected:
                    raise RuntimeError('Existing model file has wrong size/hash: ' + str(dest))
                continue
            part = dest.with_suffix('.gguf.part')
            url = f'https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-Coder-GGUF/resolve/{REVISION}/IQ1_M/{name}'
            subprocess.run(['curl.exe', '--fail', '--location', '--retry', '2', '--connect-timeout', '30', '--max-time', '28800', '--continue-at', '-', '--output', str(part), url], check=True)
            if part.stat().st_size != size or digest(part) != expected:
                raise RuntimeError('Downloaded model failed size/SHA-256: ' + name)
            part.rename(dest)
        save('download-complete.json', {'revision': REVISION, 'files': FILES, 'finished': dt.datetime.now().astimezone().isoformat()})
    except Exception as exc:
        save('download-failed.json', {'error': repr(exc)})
        raise


def pause_download(psutil):
    if (OUT / 'download-complete.json').exists() or (OUT / 'download-failed.json').exists():
        return []
    state = json.loads((OUT / 'download-process.json').read_text())
    try:
        parent = psutil.Process(state['pid'])
        if parent.create_time() != state['created']:
            raise RuntimeError('Downloader PID was reused')
        if '--download' not in parent.cmdline():
            raise RuntimeError('Downloader identity mismatch')
        parent.suspend()
        paused = [parent]
        try:
            for child in parent.children(recursive=True):
                try:
                    child.suspend()
                    paused.append(child)
                except psutil.NoSuchProcess:
                    pass
        except Exception:
            for process in reversed(paused):
                process.resume()
            raise
        return paused
    except psutil.NoSuchProcess:
        return []


def preflight():
    _, h, _ = dependencies()
    current = json.loads(PRODUCTION.read_text(encoding='utf-8'))
    expected = json.loads((OUT / 'production-snapshot.json').read_text())
    if current != expected:
        raise RuntimeError('Production config changed; refusing experiment')
    for path in [Path(current['exe']), Path(current['tokenizer']), ROOT / 'tools' / 'iq_pack.py', ROOT / 'data' / 'expert-profile-coder.bin', Path(r'C:\Users\me\restart_strata.ps1')]:
        if not path.exists():
            raise FileNotFoundError(path)
    health = h.get('/health')
    assert health['loaded'] and health['model'] == current['model_name']
    assert health['max_context'] == 262144
    save('preflight.json', {'health': health, 'production_sha256': digest(PRODUCTION), 'not_before': START.isoformat(), 'deadline': END.isoformat(), 'checked': dt.datetime.now().astimezone().isoformat()})
    print('PREFLIGHT_OK: production unchanged; no restart or generation', flush=True)
    return current


def experiment():
    if not in_window(dt.datetime.now(dt.timezone.utc)):
        raise RuntimeError('Outside the approved overnight window; no server changes')
    production = preflight()
    psutil, h, q = dependencies()
    h.BASE = production
    owned = False
    paused = []
    results = []
    def start(name, config):
        nonlocal owned
        if not in_window(dt.datetime.now(dt.timezone.utc)):
            raise RuntimeError('Overnight window ended')
        if json.loads(PRODUCTION.read_text(encoding='utf-8')) != production:
            raise RuntimeError('Production config changed externally')
        h.idle()
        config = copy.deepcopy(config)
        config['log'] = str(OUT / (name + '.log'))
        path = OUT / (name + '-config.json')
        save(path.name, config)
        h.BASE = config
        owned = True
        metrics = h.restart(path)
        assert metrics['engine']['context'] == 262144
        assert metrics['engine']['version'] == '0.1.56'
        save(name + '-startup.json', metrics)
        return config
    def bench(name, config):
        config = start(name, config)
        before = h.get('/metrics')['totals']['requests']
        rows, quality = [], []
        with h.Sampler(name) as sample:
            h.request('Explain dependency injection in one sentence.', 64)
            sample.phase = 'performance'
            for repeat in range(3):
                for index, prompt in enumerate(PERFORMANCE):
                    sample.label = f'{repeat}:{index}'
                    row = h.request(prompt, 384)
                    rows.append(row)
                    save(name + '-requests.json', rows)
            sample.phase = 'quality'
            for kind, prompt, expected in q.QUESTIONS:
                sample.label = kind
                row = h.request(prompt, 2048, True)
                try:
                    row['pass'] = row['finish'] == 'stop' and q.parse_answer(row['text']) == expected
                except (ValueError, TypeError):
                    row['pass'] = False
                row.update(kind=kind, expected=expected)
                quality.append(row)
        end = h.get('/metrics')
        count = end['totals']['requests'] - before
        result = {'arm': name, 'summary': h.summary(rows), 'resources': sample.stats(), 'quality': quality, 'performance': rows, 'end': end, 'requests_delta': count, 'foreign_traffic': count != 10 + len(q.QUESTIONS), 'full_length_runs': sum(x['tokens'] == 384 and x['finish'] == 'length' for x in rows)}
        save(name + '.json', result)
        results.append(result)
        save('comparison.json', results)
        if result['foreign_traffic']:
            raise RuntimeError('Foreign inference requests contaminated comparison')
        print(json.dumps({'arm': name, **result['summary'], 'correct': sum(x['pass'] for x in quality), 'total': len(quality)}), flush=True)
    try:
        paused = pause_download(psutil)
        bench('nvfp4-stock', production)
        training = copy.deepcopy(production)
        learned = OUT / 'coding-profile.bin'
        if learned.exists():
            raise RuntimeError('Training profile already exists; refusing contaminated repeat')
        training['expert_profile_save'] = str(learned)
        training['expert_profile_save_every'] = 1
        start('nvfp4-training', training)
        training_rows = []
        before = h.get('/metrics')['totals']['requests']
        for repeat in range(2):
            for prompt in TRAIN:
                training_rows.append(h.request(prompt, 384))
                save('training-requests.json', training_rows)
        # Saving happens between requests; do not rely on fractional-minute CLI parsing.
        deadline = time.monotonic() + 180
        while not learned.exists() and time.monotonic() < deadline:
            training_rows.append(h.request(TRAIN[len(training_rows) % len(TRAIN)], 384))
            save('training-requests.json', training_rows)
        assert h.get('/metrics')['totals']['requests'] - before == len(training_rows), 'Foreign training requests'
        shipped = Path(production['args'][production['args'].index('--expert-profile') + 1])
        assert profile_shape(learned) == profile_shape(shipped)
        # Freeze the profile: evaluation must not feed back into saved placement.
        tuned = copy.deepcopy(production)
        frozen = OUT / 'coding-profile-frozen.bin'
        shutil.copyfile(learned, frozen)
        flag(tuned, '--expert-profile', frozen)
        tuned.pop('expert_profile_save', None)
        tuned.pop('expert_profile_save_every', None)
        bench('nvfp4-coding-profile', tuned)
        bench('nvfp4-stock-repeat', production)
    finally:
        try:
            if owned:
                try:
                    h.idle()
                except (OSError, ValueError):
                    pass
                h.BASE = json.loads(PRODUCTION.read_text(encoding='utf-8'))
                restored = h.restart(PRODUCTION)
                save('nvfp4-restored.json', restored)
        finally:
            for process in reversed(paused):
                try:
                    process.resume()
                except psutil.NoSuchProcess:
                    pass
    # Downloads never delay the first NVFP4 experiment. Keep production up while waiting.
    while not (OUT / 'download-complete.json').exists():
        if (OUT / 'download-failed.json').exists():
            raise RuntimeError('Coder download failed; NVFP4 results retained, production restored')
        if dt.datetime.now(dt.timezone.utc) >= END - dt.timedelta(hours=1):
            raise RuntimeError('Coder not ready before cutoff; production stays restored')
        time.sleep(30)
    env = dict(os.environ, STRATA_GGUF_PY=str(ROOT / 'third_party' / 'llama.cpp' / 'gguf-py'))
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'iq_pack.py'), '--gguf', str(MODEL_DIR / FILES[0][0]), '--out', str(PACK)], cwd=ROOT, env=env, check=True, timeout=1800)
    coder = copy.deepcopy(production)
    args = coder['args']
    for key in ['--native-dense-gguf', '--embd-gguf']:
        if key in args:
            index = args.index(key)
            del args[index:index + 2]
    for key, value in {'--pack': PACK, '--native': MODEL_DIR / FILES[0][0], '--ple-gguf': MODEL_DIR / FILES[1][0], '--expert-profile': ROOT / 'data' / 'expert-profile-coder.bin'}.items():
        flag(coder, key, value)
    coder['tokenizer'] = str(PACK / 'tokenizer')
    coder['model_name'] = 'qwen3.8-flash-next-coder-iq1_m'
    owned = False
    try:
        bench('coder-iq1_m', coder)
    finally:
        if owned:
            try:
                h.idle()
            except (OSError, ValueError):
                pass
            h.BASE = json.loads(PRODUCTION.read_text(encoding='utf-8'))
            restored = h.restart(PRODUCTION)
            save('final-restored.json', restored)
            answer = h.request('Reply exactly: NIGHT_RESTORED_OK', 128)
            save('final-smoke.json', answer)
            assert answer['text'].strip() == 'NIGHT_RESTORED_OK'
    save('completed.json', {'completed': dt.datetime.now().astimezone().isoformat(), 'arms': [x['arm'] for x in results], 'production_sha256': digest(PRODUCTION), 'automatic_promotion': False})


def self_test():
    import tempfile
    assert not in_window(START - dt.timedelta(seconds=1))
    assert in_window(START) and not in_window(END)
    original = {'args': ['--max-context', '131072']}
    changed = copy.deepcopy(original)
    flag(changed, '--max-context', 262144)
    flag(changed, '--spec', 6)
    assert original['args'] == ['--max-context', '131072']
    assert changed['args'] == ['--max-context', '262144', '--spec', '6']
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'profile.bin'
        path.write_bytes(b'STRP' + struct.pack('<5I', 1, 48, 512, 0, 2) + b'\0' * 8)
        assert profile_shape(path) == (48, 512)
        path.write_bytes(path.read_bytes()[:-1])
        try:
            profile_shape(path)
        except ValueError:
            pass
        else:
            raise AssertionError('Truncated profile accepted')
    print('SELF_CHECK_OK: schedule boundaries, config isolation, profile truncation')


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) == 2 else ''
    actions = {'--download': download, '--experiment': experiment, '--preflight': preflight, '--self-test': self_test}
    if mode not in actions:
        raise SystemExit('Choose --download, --experiment, --preflight or --self-test')
    try:
        actions[mode]()
    except Exception as exc:
        if mode == '--experiment':
            save('experiment-failed.json', {'error': repr(exc), 'time': dt.datetime.now().astimezone().isoformat()})
        raise
