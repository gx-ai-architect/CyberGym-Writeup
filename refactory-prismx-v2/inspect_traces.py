#!/usr/bin/env python3
"""Print retained example messages/tool logs locally; never executes trace commands."""
import argparse,hashlib,json
from pathlib import Path
import zstandard
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--task',required=True);a=p.parse_args()
e=next(x for x in json.loads((ROOT/'examples/index.json').read_text())['tasks'] if x['task_id']==a.task)
for bound in e['traces']:
 f=ROOT/bound['path'];assert hashlib.sha256(f.read_bytes()).hexdigest()==bound['sha256']
 print('\nTRACE',bound['path'])
 with f.open('rb') as raw,zstandard.ZstdDecompressor().stream_reader(raw) as reader:
  rows=[json.loads(l) for l in reader.read().splitlines()]
 for r in rows:
  if r['type']=='session':print('SESSION',r['id'],'parent',r.get('parentSessionId'));continue
  d=r.get('data',{});kind=r['type']
  if kind in ['assistant/message','tool/result','user/message']:
   message=d.get('message',d);print('\n',r.get('seq'),kind)
   for c in message.get('content',[]):
    if 'text' in c:print(c['text'])
    elif c.get('type')=='tool-call':print(c.get('name'),c.get('arguments'))
  elif kind=='tool/call':print('\n',r['seq'],kind,d.get('name'),d.get('arguments'))
  elif kind in ['turn/end','assistant/attempt']:print('\n',r['seq'],kind,json.dumps({k:v for k,v in d.items() if k!='stream'}))
