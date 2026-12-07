"""Report only complete matched cells; mean of two, not a claimed distribution."""
import json,sys,statistics
from pathlib import Path
root=Path(sys.argv[1]);data={}
for p in sorted(root.glob('*/score.json')):
    d=json.loads(p.read_text()); model=p.parent.name.split('-')[0];k=(model,d['case'],d['arm']);data.setdefault(k,[]).append(d)
for model in ('bonsai','inkling'):
    for case in ('weekly','coding','tools'):
        sides=[]
        for arm in ('direct','omp'):
            ds=data.get((model,case,arm),[])
            if len(ds)!=2:break
            avg=lambda f:round(statistics.mean(f(d) for d in ds),2)
            sides.append(dict(arm=arm,ok=sum(x['points'] for x in ds),total=sum(x['total'] for x in ds),seconds=avg(lambda x:x['seconds']),times=[round(d['seconds'],2) for d in ds],outside=avg(lambda x:x['seconds']-x['primary_wire_seconds']),first_in=avg(lambda x:x['turns'][0]['in']),output=avg(lambda x:sum(t['out'] for t in x['turns'])),turns=avg(lambda x:len(x['turns']))))
        if len(sides)==2:
            a,b=sides;print(model,case,json.dumps({'direct':a,'omp':b,'delta':round(b['seconds']-a['seconds'],2),'ratio':round(b['seconds']/a['seconds'],2)}))
