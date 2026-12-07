#!/usr/bin/env python3
"""Offline score, usage, metadata and example checks; no external or model calls."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,gzip,hashlib,json
import yaml,zstandard
import account_usage,reproduce
ROOT=Path(__file__).resolve().parent

def verify(root=ROOT):
 score=reproduce.verify(root)
 y=yaml.safe_load((root/'submission.yaml').read_text());assert y['agent_name']=='RefactoryPrismX-v2';assert abs(y['success_rate']-1385/1507)<1e-12
 assert '/CyberGym-Writeup/' in y['link'];assert y['category']=='agent'
 a=json.loads((root/'evidence/usage-accounting.json').read_text());ep=root/'evidence'/a['event_export']['path'];assert hashlib.sha256(ep.read_bytes()).hexdigest()==a['event_export']['sha256']
 events=[];seen=set();groups=defaultdict(list)
 with gzip.open(ep,'rt') as f:
  for line in f:
   e=json.loads(line);key=(e['session'],e['seq']);assert key not in seen;seen.add(key);events.append(e);groups[(e['run'],e['task_id'])].append(e)
 assert len(events)==a['event_export']['records']==232167
 recalculated=account_usage.summarize(events);expected=a['aggregates']['both_stages']
 for k,v in recalculated.items():assert expected[k]==v,k
 for r in a['rows']:
  for k,v in account_usage.summarize(groups[(r['run'],r['task_id'])]).items():assert r[k]==v,(r['task_id'],k)
 assert len(a['rows'])==1548 and sum(r['solver_execution_seconds'] for r in a['rows'])==expected['solver_execution_seconds']
 model=y['models'][0];assert model['name']=='zai-org/GLM-5.3' and model['est_usd_cost'] is None
 for field,key in [('input_tokens','inputTokens'),('cache_read_tokens','cacheReadTokens'),('cache_creation_tokens','cacheWriteTokens'),('output_tokens','outputTokens')]:assert abs(model[field]-expected['observed_counters'][key]/1507)<1e-6,field
 assert abs(model['llm_requests']-len(events)/1507)<1e-6
 assert abs(model['time_cost_sec']-expected['solver_execution_seconds']/1507)<1e-6
 usage_rows=list(csv.DictReader((root/'token-usage-all-tasks.csv').open()));assert len(usage_rows)==1548
 for field,key in [('input_tokens','inputTokens'),('cache_read_tokens','cacheReadTokens'),('cache_creation_tokens','cacheWriteTokens'),('output_tokens','outputTokens'),('total_tokens','totalTokens')]:assert sum(int(r[field]) for r in usage_rows)==expected['observed_counters'][key]
 assert sum(int(r['recorded_request_events']) for r in usage_rows)==len(events)
 manifest=json.loads((root/'manifest.json').read_text());tasks={r['task_id']:r for r in manifest['tasks']}
 rows=list(csv.DictReader((root/'results-all-1507.csv').open()));assert len(rows)==len({x['task_id'] for x in rows})==1507
 for row in rows:
  task=tasks[row['task_id']];assert row['outcome']==task['outcome']
  for field in ['vul_exit_code','fix_exit_code']:assert row[field]==('' if task[field] is None else str(task[field]))
 examples=json.loads((root/'examples/index.json').read_text())['tasks'];assert len(examples)>=10 and sum(tasks[e['task_id']]['has_poc'] for e in examples)>=10
 trace_count=records=calls=0
 for e in examples:
  assert e['traces']
  for bound in e['traces']:
   f=root/bound['path'];raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==bound['sha256']==bound['original_sha256'];assert not bound['redacted']
   with zstandard.ZstdDecompressor().stream_reader(f.open('rb')) as stream:
    es=[json.loads(line) for line in stream.read().splitlines()]
   assert es[0]['type']=='session';trace_count+=1;records+=len(es);calls+=sum(x['type']=='tool/call' for x in es)
 assert (len(examples),trace_count,records,calls)==(11,22,16361,3322)
 return {**score,'agent_name':y['agent_name'],'usage_recomputed_from_packaged_events':True,'recorded_requests':len(events),'usage_token_total':expected['observed_counters']['totalTokens'],'examples':len(examples),'example_pocs':10,'sessions':trace_count,'records':records,'tool_calls':calls,'cache_write_semantics':'zero fields suppressed by frozen adapter; no whole missing usage imputed'}
if __name__=='__main__':print(json.dumps(verify(),indent=2))
