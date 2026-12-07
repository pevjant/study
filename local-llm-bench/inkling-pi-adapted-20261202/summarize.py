"""collect.py가 만든 score.json + 토큰 사용량 + 개인보고 audit.json 자동 확인 → summary.json / 표 출력."""
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
rows = []
for d in sorted(p for p in root.iterdir() if (p / 'score.json').exists()):
    s = json.loads((d / 'score.json').read_text()); out = rea = turns = 0
    for line in (d / 'events.jsonl').open():
        try: e = json.loads(line)
        except ValueError: continue
        m = e.get('message') or {}
        if e.get('type') == 'message_end' and m.get('role') == 'assistant' and m.get('usage'):
            u = m['usage']; out += u.get('output', 0); rea += u.get('reasoning') or u.get('reasoningTokens') or 0; turns += 1  # pi: reasoning, OMP: reasoningTokens
    harness, label, rep, case = d.name.split('-')
    r = dict(run=d.name, harness=harness, model=label, rep=rep, case=case, rc=s['rc'], seconds=s['seconds'], tools=len(s['tools']),
             errors=len(s['tool_or_model_errors']), turns=turns, output_tokens=out, reasoning_tokens=rea, last_stop=(s['stops'] or [None])[-1],
             input_untouched=all(v for k, v in s['initial_untouched'].items() if k != 'worklog.py'))
    if case in ('repair', 'build'): r['passed'] = f"{s.get('passed', 0)}/10"
    else:
        try:
            a = json.loads((d / 'workspace/audit.json').read_text())
            r['audit_ok'] = sorted(a['ids']) == ['17', '28', '91'] and len(a['ids']) == 3 and a['minutes'] == 165
        except Exception as ex: r['audit_ok'] = f'invalid: {ex!r}'
        r['weekly_exists'] = (d / 'workspace/weekly.md').exists()
    rows.append(r)
(root / 'summary.json').write_text(json.dumps(rows, indent=1, ensure_ascii=False))
for r in rows: print(json.dumps(r, ensure_ascii=False))
