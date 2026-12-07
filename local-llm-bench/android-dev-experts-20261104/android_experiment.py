"""One-shot development placement experiment; production JSON remains unchanged."""
import copy
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import random
import struct
import sys

OUT = Path(__file__).resolve().parent
PREVIOUS = Path(r'C:\Users\me\coding-experts-20261104')
ROOT = Path(r'C:\Users\me\Workspace\Strata')
PRODUCTION = ROOT / 'strata-nvfp4.json'


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2), encoding='utf-8')


def routing_counts(blob):
    """Reject incomplete records rather than silently bias a language comparison."""
    counts = Counter()
    offset = 0
    records = 0
    while offset < len(blob):
        if len(blob) - offset < 8:
            raise ValueError('Truncated routing header')
        layer, k = struct.unpack_from('<ii', blob, offset)
        if not 0 <= layer < 48 or not 1 <= k <= 512:
            raise ValueError('Invalid routing header')
        end = offset + 8 + 8 * k
        if end > len(blob):
            raise ValueError('Truncated routing record')
        ids = struct.unpack_from('<' + 'i' * k, blob, offset + 8)
        if any(not 0 <= expert < 512 for expert in ids):
            raise ValueError('Invalid expert id')
        counts.update((layer, expert) for expert in ids)
        records += 1
        offset = end
    if not records:
        raise ValueError('No observed routing records')
    return counts, records


def self_check():
    record = struct.pack('<ii2i2f', 4, 2, 7, 9, 0.2, 0.8)
    counts, records = routing_counts(record * 2)
    assert counts == {(4, 7): 2, (4, 9): 2} and records == 2
    for bad in [b'', record[:-1], record + b'x', struct.pack('<ii', 48, 1), struct.pack('<iiif', 0, 1, 512, 1.0)]:
        try:
            routing_counts(bad)
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted invalid trace')
    import make_profile as mp
    base = [(layer, expert) for expert in range(512) for layer in range(48)]
    ranked, _ = mp.rank_profile(base, Counter({(47, 511): 9, (0, 2): 3}), reorder=True)
    assert ranked[:2] == [(47, 511), (0, 2)]
    assert len(ranked) == len(set(ranked)) == 24576
    assert set(ranked) == set(base)
    print('SELF_CHECK_OK: trace boundaries, routing counts, full expert preservation', flush=True)


def run():
    sys.path.insert(0, str(PREVIOUS))
    import coding_experiment as c
    _, h, q = c.dependencies()
    sys.path.insert(0, str(OUT))
    import make_profile as mp
    h.OUT = OUT
    corpus = json.loads((OUT / 'corpus.json').read_text())
    production_bytes = PRODUCTION.read_bytes()
    production = json.loads(production_bytes)
    assert production == json.loads((OUT / 'production-before.json').read_text())
    assert production['model_name'] == 'qwen3.8-flash-next-nvfp4-gptq'
    assert production['args'][production['args'].index('--max-context') + 1] == '262144'
    assert production['env']['STRATA_ROUTE_TAIL_SKIP'] == '0'
    assert not (OUT / 'training-trace.bin').exists(), 'Refusing a contaminated repeat'
    mixed_profile = PREVIOUS / 'coding-profile-frozen.bin'
    original_profile = Path(production['args'][production['args'].index('--expert-profile') + 1])
    base_pairs = mp.read_profile(original_profile)
    assert len(base_pairs) == len(set(base_pairs)) == 24576
    assert set(mp.read_profile(mixed_profile)) == set(base_pairs)
    save('preflight.json', {'health': h.get('/health'), 'production_sha256': hashlib.sha256(production_bytes).hexdigest(), 'previous_profile_sha256': c.digest(mixed_profile)})
    owned = False
    results = []

    def start(name, config):
        nonlocal owned
        assert PRODUCTION.read_bytes() == production_bytes, 'External production config change'
        h.idle()
        config = copy.deepcopy(config)
        config['log'] = str(OUT / (name + '.log'))
        config.pop('expert_profile_save', None)
        config.pop('expert_profile_save_every', None)
        save(name + '-config.json', config)
        h.BASE = config
        owned = True
        metrics = h.restart(OUT / (name + '-config.json'))
        assert metrics['engine']['context'] == 262144
        assert metrics['engine']['version'] == '0.1.56'
        save(name + '-startup.json', metrics)
        return config

    def bench(name, config):
        config = start(name, config)
        assert '--dump-routing' not in config['args']
        before = h.get('/metrics')['totals']['requests']
        rows, quality = [], []
        with h.Sampler(name) as sample:
            h.request('Explain dependency injection in one sentence.', 64)
            sample.phase = 'performance'
            for repeat in range(2):
                for kind, prompt in corpus['performance']:
                    sample.label = f'{repeat}:{kind}'
                    row = h.request(prompt, 384)
                    row.update(kind=kind, repeat=repeat)
                    rows.append(row)
                    save(name + '-requests.json', rows)
            sample.phase = 'quality'
            for kind, prompt, expected in list(q.QUESTIONS) + corpus['quality']:
                sample.label = kind
                row = h.request(prompt, 2048, True)
                try:
                    row['pass'] = row['finish'] == 'stop' and q.parse_answer(row['text']) == expected
                except (ValueError, TypeError):
                    row['pass'] = False
                row.update(kind=kind, expected=expected)
                quality.append(row)
                save(name + '-quality.json', quality)
        end = h.idle()
        count = end['totals']['requests'] - before
        result = {'arm': name, 'summary': h.summary(rows), 'resources': sample.stats(), 'performance': rows, 'quality': quality, 'end': end, 'requests_delta': count, 'expected_requests': 1 + len(rows) + len(quality), 'full_length_runs': sum(x['tokens'] == 384 and x['finish'] == 'length' for x in rows)}
        save(name + '.json', result)
        results.append(result)
        save('comparison.json', results)
        assert count == result['expected_requests'], 'Foreign inference requests'
        assert result['full_length_runs'] == len(rows), 'Unmatched output length'
        assert result['resources']['sampling_errors'] == 0, 'Incomplete telemetry'
        print(json.dumps({'arm': name, **result['summary'], 'correct': sum(x['pass'] for x in quality), 'total': len(quality)}), flush=True)

    try:
        training = copy.deepcopy(production)
        c.flag(training, '--expert-profile', mixed_profile)
        trace = OUT / 'training-trace.bin'
        c.flag(training, '--dump-routing', trace)
        start('development-routing', training)
        before = h.get('/metrics')['totals']['requests']
        training_counts = Counter()
        trace_rows = []
        offset = 0

        def traced_request(kind, prompt, phase, repeat=None, task=None):
            nonlocal offset
            row = h.request(prompt, 384)
            h.idle()
            with trace.open('rb') as stream:
                stream.seek(offset)
                blob = stream.read()
            counts, records = routing_counts(blob)
            row.update(kind=kind, phase=phase, repeat=repeat, task=task, trace_start=offset, trace_end=offset + len(blob), routing_records=records, routed_calls=sum(counts.values()), unique_pairs=len(counts))
            offset += len(blob)
            row['counts'] = [[layer, expert, value] for (layer, expert), value in sorted(counts.items())]
            trace_rows.append(row)
            save('routing-requests.json', trace_rows)
            print(json.dumps({'phase': phase, 'kind': kind, 'request': len(trace_rows), 'records': records, 'tokens': row['tokens']}), flush=True)
            return counts

        order = list(corpus['training'])
        random.Random(20261104).shuffle(order)
        for kind, prompt in order:
            training_counts.update(traced_request(kind, prompt, 'training'))
        ranked, rank_counts = mp.rank_profile(base_pairs, training_counts, reorder=True)
        assert len(ranked) == len(set(ranked)) == 24576
        assert set(ranked) == set(base_pairs), 'Expert preservation failure'
        candidate = OUT / 'android-dev-profile.bin'
        mp.write_profile(candidate, ranked)
        assert mp.read_profile(candidate) == ranked
        save('profile.json', {'sha256': c.digest(candidate), 'ranking': rank_counts, 'training_requests': len(order), 'training_categories': dict(Counter(x[0] for x in order)), 'pairs': len(ranked), 'method': 'tools/make_profile.py rank_profile reorder=True, training trace frequency only; matched language probes excluded'})
        print('TRAINING_PROFILE_SAVED', flush=True)
        # Same tasks, same English instruction, only target programming language changes.
        for repeat in range(2):
            probes = [(language, task, prompt) for language in corpus['languages'] for task, prompt in enumerate(corpus['matched_tasks'])]
            random.Random(9100 + repeat).shuffle(probes)
            for language, task, prompt in probes:
                traced_request(language, 'Use ' + language + '. ' + prompt, 'language-probe', repeat, task)
        assert h.get('/metrics')['totals']['requests'] - before == len(trace_rows), 'Foreign routing requests'
        save('routing-complete.json', {'requests': len(trace_rows), 'trace_bytes': offset, 'trace_sha256': c.digest(trace)})
        bench('stock-before', production)
        mixed = copy.deepcopy(production)
        c.flag(mixed, '--expert-profile', mixed_profile)
        bench('mixed-coding', mixed)
        tuned = copy.deepcopy(production)
        c.flag(tuned, '--expert-profile', candidate)
        bench('android-development', tuned)
        bench('stock-after', production)
    finally:
        if owned:
            try:
                h.idle()
            except (OSError, ValueError):
                pass
            h.BASE = json.loads(PRODUCTION.read_text(encoding='utf-8'))
            restored = h.restart(PRODUCTION)
            save('restored.json', restored)
            answer = h.request('Reply exactly: ANDROID_EXPERIMENT_RESTORED', 128)
            save('restore-smoke.json', answer)
            assert answer['text'].strip() == 'ANDROID_EXPERIMENT_RESTORED'
    assert PRODUCTION.read_bytes() == production_bytes
    save('completed.json', {'completed': dt.datetime.now().astimezone().isoformat(), 'arms': [x['arm'] for x in results], 'production_sha256': c.digest(PRODUCTION), 'promoted': False})
    print('EXPERIMENT_COMPLETED_AND_RESTORED', flush=True)


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-check']:
        self_check()
    elif sys.argv[1:] == ['--run']:
        try:
            run()
        except Exception as exc:
            save('failed.json', {'error': repr(exc), 'time': dt.datetime.now().astimezone().isoformat()})
            raise
    else:
        raise SystemExit('Choose --self-check or --run')
