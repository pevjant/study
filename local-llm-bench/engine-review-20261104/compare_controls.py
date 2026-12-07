"""Compare existing Strata controls; never write the production configuration."""
import copy
import datetime
import hashlib
import json
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
PREVIOUS = Path(r'C:\Users\me\coding-experts-20261104')
CORPUS = Path(r'C:\Users\me\android-dev-experts-20261104\corpus.json')
PRODUCTION = Path(r'C:\Users\me\Workspace\Strata\strata-nvfp4.json')


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2), encoding='utf-8')


def variant(base, name):
    config = copy.deepcopy(base)
    if name == 'pcie-auto':
        index = config['args'].index('--pcie-frac')
        del config['args'][index:index + 2]
    elif name == 'adapt-async':
        assert '--adapt-async' not in config['args']
        config['args'] += ['--adapt-async', '1']
    elif name not in ('baseline-before', 'baseline-after'):
        raise ValueError(name)
    return config


def self_check():
    base = {'args': ['--pcie-frac', '0.20', '--max-context', '262144'], 'env': {'STRATA_ROUTE_TAIL_SKIP': '0'}}
    before = copy.deepcopy(base)
    assert variant(base, 'pcie-auto')['args'] == ['--max-context', '262144']
    assert variant(base, 'adapt-async')['args'] == before['args'] + ['--adapt-async', '1']
    assert variant(base, 'baseline-after') == before
    assert base == before
    try:
        variant(base, 'unknown')
    except ValueError:
        pass
    else:
        raise AssertionError('Unknown experiment accepted')
    print('SELF_CHECK_OK: isolated variants; unknown arm refused', flush=True)


def run():
    sys.path.insert(0, str(PREVIOUS))
    import coding_experiment as c
    _, h, q = c.dependencies()
    h.OUT = OUT
    original = PRODUCTION.read_bytes()
    base = json.loads(original)
    profile = Path(base['args'][base['args'].index('--expert-profile') + 1])
    profile_hash = c.digest(profile)
    assert base['model_name'] == 'qwen3.8-flash-next-nvfp4-gptq'
    assert base['args'][base['args'].index('--max-context') + 1] == '262144'
    assert base['env']['STRATA_ROUTE_TAIL_SKIP'] == '0'
    assert not (OUT / 'production-snapshot.json').exists(), 'Refusing contaminated repeat'
    save('production-snapshot.json', base)
    corpus = json.loads(CORPUS.read_text())
    results = []
    owned = False
    try:
        for name in ('baseline-before', 'pcie-auto', 'adapt-async', 'baseline-after'):
            assert PRODUCTION.read_bytes() == original, 'External production change'
            assert c.digest(profile) == profile_hash, 'External profile change'
            h.idle()
            config = variant(base, name)
            config['log'] = str(OUT / (name + '.log'))
            save(name + '-config.json', config)
            h.BASE = config
            owned = True
            startup = h.restart(OUT / (name + '-config.json'))
            save(name + '-startup.json', startup)
            assert startup['engine']['version'] == '0.1.56'
            assert startup['engine']['context'] == 262144
            before = startup['totals']['requests']
            rows, quality = [], []
            with h.Sampler(name) as sampler:
                h.request('Explain dependency injection in one sentence.', 64)
                sampler.phase = 'performance'
                for repeat in range(2):
                    for kind, prompt in corpus['performance']:
                        sampler.label = f'{repeat}:{kind}'
                        row = h.request(prompt, 384)
                        row.update(kind=kind, repeat=repeat)
                        rows.append(row)
                        save(name + '-requests.json', rows)
                        assert row['tokens'] == 384 and row['finish'] == 'length', 'Unmatched length'
                sampler.phase = 'quality'
                for kind, prompt, expected in list(q.QUESTIONS) + corpus['quality']:
                    sampler.label = kind
                    row = h.request(prompt, 2048, True)
                    try:
                        row['pass'] = row['finish'] == 'stop' and q.parse_answer(row['text']) == expected
                    except (ValueError, TypeError):
                        row['pass'] = False
                    row.update(kind=kind, expected=expected)
                    quality.append(row)
                    save(name + '-quality.json', quality)
            end = h.idle()
            result = {'arm': name, 'summary': h.summary(rows), 'resources': sampler.stats(), 'performance': rows, 'quality': quality, 'end': end, 'requests_delta': end['totals']['requests'] - before, 'expected_requests': 1 + len(rows) + len(quality)}
            save(name + '.json', result)
            results.append(result)
            save('comparison.json', results)
            assert result['requests_delta'] == result['expected_requests'], 'Foreign requests'
            assert result['resources']['sampling_errors'] == 0, 'Incomplete telemetry'
            print(json.dumps({'arm': name, **result['summary'], 'correct': sum(x['pass'] for x in quality), 'total': len(quality)}), flush=True)
    finally:
        if owned:
            try:
                h.idle()
            except (OSError, ValueError):
                pass
            h.BASE = json.loads(PRODUCTION.read_bytes())
            save('restored.json', h.restart(PRODUCTION))
            answer = h.request('Reply exactly ENGINE_REVIEW_RESTORED', 128)
            save('restore-smoke.json', answer)
            assert answer['text'].strip() == 'ENGINE_REVIEW_RESTORED'
    assert PRODUCTION.read_bytes() == original
    assert c.digest(profile) == profile_hash
    save('completed.json', {'time': datetime.datetime.now().astimezone().isoformat(), 'production_sha256': hashlib.sha256(original).hexdigest(), 'profile_sha256': profile_hash, 'arms': [x['arm'] for x in results], 'promoted': False})
    print('COMPARISON_COMPLETE_PRODUCTION_RESTORED', flush=True)


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-check']:
        self_check()
    elif sys.argv[1:] == ['--run']:
        try:
            run()
        except Exception as exc:
            save('failed.json', {'error': repr(exc)})
            raise
    else:
        raise SystemExit('Choose --self-check or --run')
