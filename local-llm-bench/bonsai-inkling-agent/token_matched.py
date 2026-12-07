"""Near-246K Inkling follow-up: same evidence and placements, less filler for its tokenizer."""
import json
import sys
from pathlib import Path
from urllib.request import urlopen
import astra as a

if __name__=='__main__':
    a.MODEL=json.load(urlopen(a.BASE+'/v1/models'))['data'][0]['id'];out=Path(sys.argv[1]);out.mkdir(exist_ok=True);post=a.post
    for cap in (240,2048):
        def resized(path,body): return post(path,dict(body,max_tokens=cap))
        a.post=resized
        d=a.longcase(14450,0);(out/f'near246k-cap{cap}.json').write_text(json.dumps(d,indent=1));print(a.MODEL,'near246k',cap,d['matches'],d['usage'],flush=True)
