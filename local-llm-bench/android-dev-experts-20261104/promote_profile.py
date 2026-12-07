"""Apply only the verified expert-profile path; roll back on smoke failure."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

OUT = Path(__file__).resolve().parent
ROOT = Path(r'C:\Users\me\Workspace\Strata')
PRODUCTION = ROOT / 'strata-nvfp4.json'
STABLE = ROOT / 'data' / 'expert-profile-android-dev-20261104.bin'
BACKUP = ROOT / 'data' / 'strata-nvfp4-before-android-dev-20261104.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2), encoding='utf-8')


def main():
    sys.path.insert(0, r'C:\Users\me\coding-experts-20261104')
    import coding_experiment as c
    _, h, q = c.dependencies()
    snapshot = (OUT / 'production-before.json').read_bytes()
    original = json.loads(snapshot)
    assert PRODUCTION.read_bytes() == snapshot, 'Production changed externally'
    results = json.loads((OUT / 'comparison.json').read_text())
    assert [r['arm'] for r in results] == ['stock-before', 'mixed-coding', 'android-development', 'stock-after']
    for result in results:
        assert result['requests_delta'] == result['expected_requests'] == 27
        assert result['full_length_runs'] == 12
        assert len(result['quality']) == 14 and all(r['pass'] for r in result['quality'])
        assert result['resources']['sampling_errors'] == 0
    candidate_result = results[2]
    assert candidate_result['summary']['mean_e2e'] > max(r['summary']['mean_e2e'] for r in [results[0], results[1], results[3]])
    candidate = OUT / 'android-dev-profile.bin'
    profile = json.loads((OUT / 'profile.json').read_text())
    assert digest(candidate) == profile['sha256']
    assert profile['pairs'] == 24576 and profile['training_requests'] == 32
    assert not STABLE.exists() and not BACKUP.exists(), 'Refusing duplicate cutover'
    h.idle()
    assert PRODUCTION.read_bytes() == snapshot
    shutil.copyfile(candidate, STABLE)
    assert digest(STABLE) == profile['sha256']
    BACKUP.write_bytes(snapshot)
    target = copy.deepcopy(original)
    c.flag(target, '--expert-profile', STABLE)
    old_path = original['args'][original['args'].index('--expert-profile') + 1]
    check = copy.deepcopy(target)
    c.flag(check, '--expert-profile', old_path)
    assert check == original, 'Unexpected configuration changes'
    target_bytes = (json.dumps(target, indent=2) + '\n').encode('utf-8')
    stage = PRODUCTION.with_name('strata-nvfp4.android-staged.json')
    with stage.open('xb') as stream:
        stream.write(target_bytes)
    assert PRODUCTION.read_bytes() == snapshot
    os.replace(stage, PRODUCTION)
    try:
        h.BASE = target
        metrics = h.restart(PRODUCTION)
        assert metrics['engine']['model'] == original['model_name']
        assert metrics['engine']['context'] == 262144
        assert metrics['engine']['version'] == '0.1.56'
        before = metrics['totals']['requests']
        rows = []
        corpus = json.loads((OUT / 'corpus.json').read_text())
        for kind, prompt, expected in corpus['quality']:
            row = h.request(prompt, 2048, True)
            row.update(kind=kind, expected=expected)
            row['pass'] = row['finish'] == 'stop' and q.parse_answer(row['text']) == expected
            rows.append(row)
            save('production-quality.json', rows)
            assert row['pass'], 'Production quality failed: ' + kind
        smoke = h.request('Reply exactly: ANDROID_DEV_PROFILE_OK', 128)
        assert smoke['text'].strip() == 'ANDROID_DEV_PROFILE_OK' and smoke['finish'] == 'stop'
        end = h.idle()
        assert end['totals']['requests'] - before == len(rows) + 1, 'Foreign inference traffic during cutover'
        assert PRODUCTION.read_bytes() == target_bytes
        assert digest(STABLE) == profile['sha256']
        save('promoted.json', {'profile': str(STABLE), 'profile_sha256': profile['sha256'], 'backup': str(BACKUP), 'previous_profile': old_path, 'production_sha256': digest(PRODUCTION), 'startup': metrics, 'end': end, 'quality': rows, 'smoke': smoke, 'changed_fields': ['args[--expert-profile]']})
        print(json.dumps({'promoted': str(STABLE), 'correct': len(rows), 'smoke': smoke['text'], 'context': end['engine']['context']}), flush=True)
    except Exception:
        if PRODUCTION.read_bytes() == target_bytes:
            rollback = PRODUCTION.with_name('strata-nvfp4.android-rollback.json')
            with rollback.open('xb') as stream:
                stream.write(snapshot)
            os.replace(rollback, PRODUCTION)
            h.BASE = original
            save('promotion-rollback.json', h.restart(PRODUCTION))
        else:
            save('promotion-rollback-blocked.json', {'reason': 'External production change; refusing overwrite'})
        raise


if __name__ == '__main__':
    main()
