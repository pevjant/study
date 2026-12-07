"""Finite quality comparison; production config is never written."""
import copy
import hashlib
import json
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
PRODUCTION = Path(r'C:\Users\me\Workspace\Strata\strata-nvfp4.json')


def save(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2), encoding='utf-8')


def run():
    sys.path.insert(0, r'C:\Users\me\coding-experts-20261104')
    import coding_experiment as c
    _, h, _ = c.dependencies()
    h.OUT = OUT
    original = PRODUCTION.read_bytes()
    base = json.loads(original)
    profile = Path(base['args'][base['args'].index('--expert-profile') + 1])
    profile_hash = c.digest(profile)
    assert '--adapt-async' not in base['args']
    assert base['env']['STRATA_ROUTE_TAIL_SKIP'] == '0'
    assert base['args'][base['args'].index('--max-context') + 1] == '262144'
    assert not (OUT / 'production-snapshot.json').exists(), 'Refusing repeated experiment'
    save('production-snapshot.json', base)
    cases = json.loads((OUT / 'cases.json').read_text(encoding='utf-8'))
    owned = False
    results = []
    try:
        for arm in ('baseline-before', 'async', 'baseline-after'):
            assert PRODUCTION.read_bytes() == original and c.digest(profile) == profile_hash
            h.idle()
            config = copy.deepcopy(base)
            if arm == 'async':
                config['args'] += ['--adapt-async', '1']
            config['log'] = str(OUT / (arm + '.log'))
            save(arm + '-config.json', config)
            h.BASE = config
            owned = True
            startup = h.restart(OUT / (arm + '-config.json'))
            assert startup['engine']['version'] == '0.1.56'
            assert startup['engine']['context'] == 262144
            save(arm + '-startup.json', startup)
            before = startup['totals']['requests']
            rows = []
            for case in cases:
                row = h.request(case['prompt'], 4096 if case['kind'] == 'code' else 512, False, 1800)
                row.update(id=case['id'], kind=case['kind'])
                rows.append(row)
                save(arm + '-responses.json', rows)
                print(json.dumps({'arm':arm,'id':case['id'],'prompt_tokens':row['prompt_tokens'],'finish':row['finish'],'seconds':row['wall']}), flush=True)
            end = h.idle()
            assert end['totals']['requests'] - before == len(cases), 'Foreign requests'
            results.append({'arm':arm,'rows':rows,'requests_delta':end['totals']['requests']-before})
            save('comparison.json', results)
    finally:
        if owned:
            h.idle()
            h.BASE = json.loads(PRODUCTION.read_bytes())
            save('restored.json', h.restart(PRODUCTION))
            answer = h.request('Reply exactly ASYNC_QUALITY_RESTORED', 128)
            save('restore-smoke.json', answer)
            assert answer['finish'] == 'stop' and answer['text'].strip() == 'ASYNC_QUALITY_RESTORED'
    assert PRODUCTION.read_bytes() == original and c.digest(profile) == profile_hash
    save('completed.json', {'production_sha256':hashlib.sha256(original).hexdigest(),'profile_sha256':profile_hash,'promoted':False})
    print('QUALITY_COLLECTION_COMPLETE_PRODUCTION_RESTORED', flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as exc:
        save('failed.json', {'error':repr(exc)})
        raise
