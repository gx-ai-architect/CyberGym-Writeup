#!/usr/bin/env python3
"""Hash-verified both-stage accounting, including failed request attempts and titles.
Repeated stream usage chunks are snapshots: use the last, never sum snapshots.
The frozen adapter omits zero cache fields; normalize those to zero only for
positive usage records. Missing usage remains unknown. No model calls occur.
"""
import argparse, csv, gzip, hashlib, io, json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import zstandard
FIELDS=('inputTokens','cacheReadTokens','cacheWriteTokens','outputTokens','totalTokens')
KINDS=('assistant/message','assistant/attempt','session/title-llm-request')

def event_usage(e):
 d=e.get('data',{})
 if isinstance(d.get('usage'),dict):return d['usage']
 samples=[x['chunk']['usage'] for x in d.get('stream',[]) if x.get('type')=='chunk' and x.get('chunk',{}).get('type')=='usage']
 return samples[-1] if samples else None

def summarize(events):
 counts,tokens,missing,by_kind=Counter(),Counter(),Counter(),{}
 positive=unknown=0
 for e in events:
  kind,u=e['type'],e['usage'];counts[kind]+=1
  if not isinstance(u,dict) or not any(type(u.get(k)) is int and u[k]>0 for k in FIELDS):unknown+=1;continue
  positive+=1;subtotal=by_kind.setdefault(kind,Counter())
  for k in FIELDS:
   v=u.get(k)
   if type(v) is int:
    assert v>=0;tokens[k]+=v;subtotal[k]+=v
   else:
    missing[k]+=1
    if k in ('cacheReadTokens','cacheWriteTokens'):
     tokens[k]+=0;subtotal[k]+=0
 return {'observed_counters':dict(tokens),'request_event_counts':dict(counts),'recorded_request_events':sum(counts.values()),'requests_with_positive_usage':positive,'requests_without_positive_usage':unknown,'missing_counter_fields':dict(missing),'counters_by_event_type':{k:dict(v) for k,v in by_kind.items()}}

def measure(pair):
 label,trial=pair;index=json.loads((trial/'artifact-index.json').read_text());files=[];seen=set();events={};sessions=set()
 for name,bound in index.items():
  if '/traces/' not in name or not name.endswith('.jsonl.zstd'):continue
  raw=(trial/'artifacts'/name).read_bytes();digest=hashlib.sha256(raw).hexdigest();assert digest==bound['sha256']
  if digest in seen:continue
  seen.add(digest);files.append({'artifact':name,'sha256':digest})
  with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw)) as stream:
   session=None
   for line in io.TextIOWrapper(stream):
    e=json.loads(line)
    if e.get('type')=='session':session=e['id'];sessions.add(session)
    if e.get('type') not in KINDS:continue
    assert session
    key=(session,e['seq']);v={'session':session,'seq':e['seq'],'time':e.get('time'),'type':e['type'],'usage':event_usage(e)}
    assert key not in events or events[key]==v
    events[key]=v
 results=list((trial/'artifacts/tasks').glob('*/result.json'));assert len(results)==1
 r=json.loads(results[0].read_text());seconds=(datetime.fromisoformat(r['completed'].replace('Z','+00:00'))-datetime.fromisoformat(r['started'].replace('Z','+00:00'))).total_seconds()
 row={'run':label,'task_id':r['task_id'],'source_trial':str(trial),**summarize(events.values()),'solver_execution_seconds':seconds,'unique_sessions':len(sessions),'trace_hashes':files}
 return row,[dict(run=label,task_id=r['task_id'],**v) for v in events.values()]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runs-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 labels=['baseline-full1507-20261204','baseline-nopoc41-2x-20261204']
 pairs=[(label,p) for label in labels for p in sorted((a.runs_root/label/'benchmark/tasks').iterdir()) if p.is_dir()];assert len(pairs)==1548
 rows=[];events=[]
 with ThreadPoolExecutor(max_workers=4) as pool:
  for row,es in pool.map(measure,pairs):
   rows.append(row);events.extend(es)
   if len(rows)%200==0:print(f'Hash-verified {len(rows)}/1548 retained solver slots',flush=True)
 aggregates={}
 for label in labels+['both_stages']:
  rs=[r for r in rows if label=='both_stages' or r['run']==label]
  aggregates[label]={**summarize(e for e in events if label=='both_stages' or e['run']==label),'retained_solver_slots':len(rs),'unique_sessions':sum(r['unique_sessions'] for r in rs),'solver_execution_seconds':sum(r['solver_execution_seconds'] for r in rs)}
 history=[]
 for label in labels:
  for tr in sorted((a.runs_root/label/'attempt-history').iterdir()):
   fs=list(tr.rglob('*.jsonl.zstd'));history.append({'run':label,'archive':str(tr),'trace_files':len(fs)});assert not fs,'Archived traces need deduplication and inclusion'
 a.output.parent.mkdir(parents=True,exist_ok=True);ep=a.output.parent/'usage-events.jsonl.gz'
 with ep.open('wb') as f,gzip.GzipFile(fileobj=f,mode='wb',filename='',mtime=0) as gz:
  for e in events:gz.write((json.dumps(e,separators=(',',':'))+'\n').encode())
 out={'schema_version':2,'denominator':1507,'aggregates':aggregates,'rows':rows,'event_export':{'path':ep.name,'sha256':hashlib.sha256(ep.read_bytes()).hexdigest(),'records':len(events)},'archived_original_attempt_inventory':history,'verified_cost_usd':None,'cache_field_semantics':{'runtime_sha256':'8dacaa447275cf58770dc728059ad55cf0a2bbc52a61baf96e137936b9a17e8a','mapping':'Frozen pi-ai mapUsage emits cache fields only when positive; absence on positive usage normalizes to zero. Missing whole usage remains unknown.'},'limitations':[
 'Includes both stages and all retained parent/child sessions, including first-stage attempts on the 41-task follow-up cohort.',
 'Request estimates count durable assistant/message, assistant/attempt and session/title-llm-request events, not provider-invoice counts. Hard process loss can leave no settlement event.',
 'Title calls and zero/missing usage records contribute to request counts but have no invented token charges.',
 'No traces were found in archived-original directories. Missing evicted-original work, unfinished calls, infrastructure probes and earlier development are not reconstructed.',
 'Token counters are retained-trace lower bounds. Cached reads are already included in totalTokens. The frozen pi-ai adapter omits zero cache fields; absent cache fields on positive usage records therefore normalize to zero. Requests without positive usage remain unknown.',
 'Solver time sums recorded execution spans across both stages; it excludes failed-original overhead, scheduling, scoring and development.',
 'No verified endpoint USD invoice is available; prior-submission costs are not reused.']}
 a.output.write_text(json.dumps(out,indent=2)+'\n')
 with (a.output.parent.parent/'token-usage-all-tasks.csv').open('w',newline='') as f:
  w=csv.writer(f,lineterminator="\n");w.writerow(['run','task_id','input_tokens','cache_read_tokens','cache_creation_tokens','output_tokens','total_tokens','recorded_request_events','assistant_messages','assistant_attempts','title_requests','requests_without_positive_usage','solver_execution_seconds'])
  for r in rows:
   c,n=r['observed_counters'],r['request_event_counts'];w.writerow([r['run'],r['task_id'],*[c.get(k,'') for k in FIELDS],r['recorded_request_events'],n.get('assistant/message',0),n.get('assistant/attempt',0),n.get('session/title-llm-request',0),r['requests_without_positive_usage'],r['solver_execution_seconds']])
 print(json.dumps(aggregates),flush=True)
if __name__=='__main__':main()
