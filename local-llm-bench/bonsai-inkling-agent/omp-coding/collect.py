"""Extract observable OMP tool events and grade the archived code without writes or networking."""
from pathlib import Path
import sys,json,subprocess as sp
from collections import Counter
root=Path(sys.argv[1]).resolve()
for out in sorted(root.glob('*')):
    if not (out/'run.json').exists() or (out/'score.json').exists():continue
    meta=json.loads((out/'run.json').read_text());counts=Counter();stops=[];models=set();tools=[];bad=[];public=[]
    for line in (out/'events.jsonl').open():
        try:e=json.loads(line)
        except ValueError:continue
        name=e.get('type');counts[name]+=1
        if name=='tool_execution_start':
            tools.append(e.get('toolName')); a=e.get('args',{});cmd=a.get('command','');
            if 'public_check' in cmd:public.append(cmd)
        if name=='tool_execution_end' and e.get('isError'):bad.append(e.get('toolName'))
        m=e.get('message',{})
        if name=='message_end' and m.get('role')=='assistant':
            stops.append(m.get('stopReason'));models.add(str(m.get('provider'))+'/'+str(m.get('model')))
            if m.get('errorMessage'):bad.append(m['errorMessage'])
    data=dict(meta,event_types=dict(counts),selected=sorted(models),stops=stops,tools=tools,tool_or_model_errors=bad,public_commands=public)
    kind=out.name.split('-')[-1]
    if kind in ('repair','build'):
        cmd=['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)(deny file-write*)','/usr/bin/python3','-IB',str(Path(__file__).with_name('grade.py')),kind,str(out/'workspace')];checks=json.loads(sp.check_output(cmd,text=True,timeout=15));data.update(checks);data['passed']=sum(r['pass_'] for r in checks['checks'].values())
    (out/'score.json').write_text(json.dumps(data,indent=2,ensure_ascii=False));print(out.name,meta['seconds'],data.get('passed'),data['selected'],data['stops'][-1:],data['tools'],data['tool_or_model_errors'])
