import json,sys
from pathlib import Path
pages={'602d19564355e03': {'owner': 'Bora', 'key': 'Q0005', 'next': '7b84de3f3d6bade'}, '7b84de3f3d6bade': {'owner': 'Miso', 'key': 'Q0121', 'next': '2fcf8146b603ae0'}, '2fcf8146b603ae0': {'owner': 'Haru', 'key': 'Q0482', 'next': '6a2a839525bac70'}, '6a2a839525bac70': {'owner': 'Nari', 'key': 'Q0973', 'next': '0dc38ad0049c73b'}, '0dc38ad0049c73b': {'owner': 'Yuna', 'key': 'Q1444', 'next': 'da4118445d577d9'}, 'da4118445d577d9': {'owner': 'Dami', 'key': 'Q1796', 'next': 'end'}}
t=sys.argv[1]; data=pages[t]
with open("page.audit", "a") as f: f.write(t+"\n")
print(json.dumps(data))
