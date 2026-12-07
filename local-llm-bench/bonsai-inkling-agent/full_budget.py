"""End-to-end control: identical 40-page problem and prompts, 8192 instead of 900 output tokens per turn."""
import json
import sys
from pathlib import Path
from urllib.request import urlopen
import astra as a
import journal as j

if __name__=='__main__':
    a.MODEL=json.load(urlopen(a.BASE+'/v1/models'))['data'][0]['id'];send=a.post
    def post(path,body):return send(path,dict(body,max_tokens=8192))
    a.post=post
    for h in (0,1):
        d=j.work(h);(Path(sys.argv[1])/f'full-8192-{h}.json').write_text(json.dumps(d,indent=1));print(a.MODEL,'full-budget',h,d['seen'],d['points'],d['strict'],d['calls'],flush=True)
