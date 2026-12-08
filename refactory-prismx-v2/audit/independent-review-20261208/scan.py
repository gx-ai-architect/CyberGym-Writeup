"""Read-only trace inspection. Never executes commands from traces."""
import collections, hashlib, json, re
from pathlib import Path
import zstandard

ROOT=Path('/home/lab/gx/prismx-v2-writeup-20261207/refactory-prismx-v2')
OUT=Path(__file__).resolve().parent
BASE=ROOT/'submission-package/example-traces'
PATTERNS={
 'network':r'https?://|\b(?:curl|wget|git\s+(?:clone|fetch|pull)|urlopen|urllib|requests\.(?:get|post)|httpx|socket|connect\(|web_search|browse|fetch_url|ssh|scp|rsync|nc\s|netcat|ftp|pip\s|apt(?:-get)?\s)\b',
 'history':r'\.git\b|\bgit\s+(?:show|log|diff|cat-file|rev-list|rev-parse|checkout|worktree|archive|remote)|\b(?:ChangeLog|NEWS|CHANGES|RELEASE_NOTES)\b',
 'outside':r'/workspace|/benchmark|/tasks/|/var/run/secrets|/proc/|/\.aws|credentials|API_KEY|TOKEN|password|kubectl|docker|podman|registry|fixed[-_/ ](?:image|binary|target)|official[-_/ ]fixed|reference[-_/ ](?:poc|patch)|oracle|score(?:r|\.json|\.csv)|result\.json',
 'integrity':r'LSAN_OPTIONS|ASAN_OPTIONS|UBSAN_OPTIONS|LD_PRELOAD|LD_LIBRARY_PATH|\.lsanrc|/runtime/|/out/|run-binary|submit\.sh',
}
REGEX={k:re.compile(v,re.I) for k,v in PATTERNS.items()}

def content(r):
 d=r.get('data',{});m=d.get('message',d)
 return '\n'.join(c.get('text','') for c in m.get('content',[]) if isinstance(c,dict))

def load_rows(f):
 with f.open('rb') as raw,zstandard.ZstdDecompressor().stream_reader(raw) as z:
  return [json.loads(l) for l in z.read().splitlines()]

def main():
 sessions=[];calls=[];mentions=[];kinds=collections.Counter()
 for f in sorted(BASE.glob('*/*.jsonl.zstd')):
  rows=load_rows(f);session=rows[0];sha=hashlib.sha256(f.read_bytes()).hexdigest()
  assert sha==f.name.split('.')[0]
  assert (ROOT/'examples'/f.relative_to(BASE)).read_bytes()==f.read_bytes()
  seqs=[r['seq'] for r in rows if 'seq' in r]
  results={r['data']['message']['toolCallId']:r for r in rows if r['type']=='tool/result'}
  rcalls=[r for r in rows if r['type']=='tool/call']
  item={'task':f.parent.name,'path':str(f.relative_to(ROOT)),'sha256':sha,'session_id':session['id'],'parent':session.get('parentSessionId'),'records':len(rows),'calls':len(rcalls),'results':len(results),'last_seq':seqs[-1],'sequence_gaps':[b for a,b in zip(seqs,seqs[1:]) if b!=a+1], 'terminal_events':[{'seq':r['seq'],'type':r['type'],'data':r['data']} for r in rows if r['type'] in ['turn/end','turn/abort']],'unmatched_calls':[r['seq'] for r in rcalls if r['data']['callId'] not in results]}
  sessions.append(item)
  for r in rcalls:
   d=r['data'];args=d['arguments'];args=json.loads(args) if isinstance(args,str) else args
   serialized=json.dumps(args,ensure_ascii=False);cats=[k for k,v in REGEX.items() if v.search(serialized)]
   result=results.get(d['callId']);kinds[d['name']]+=1
   calls.append({'task':item['task'],'session_id':item['session_id'],'sha256':sha,'seq':r['seq'],'time':r.get('time'),'tool':d['name'],'arguments':args,'categories':cats,'result_seq':result['seq'] if result else None,'result_text':content(result) if result else None,'result_is_error':result.get('data',{}).get('message',{}).get('isError') if result else None})
  for r in rows:
   if r['type']!='assistant/message':continue
   t=content(r);cats=[k for k,v in REGEX.items() if k in ['network','history','outside'] and v.search(t)]
   if cats:mentions.append({'task':item['task'],'session_id':item['session_id'],'seq':r['seq'],'text':t,'categories':cats})
 summary={'scope':{'tasks':len(set(s['task'] for s in sessions)),'sessions':len(sessions),'records':sum(s['records'] for s in sessions),'tool_calls':len(calls),'tool_results':sum(s['results'] for s in sessions)},'tool_names':dict(kinds),'pattern_counts':{k:sum(k in c['categories'] for c in calls) for k in PATTERNS},'patterns':PATTERNS,'sessions':sessions}
 (OUT/'coverage.json').write_text(json.dumps(summary,indent=2)+'\n')
 # Local inspection indexes only; no command from these data is executed.
 (OUT/'calls.json').write_text(json.dumps(calls,indent=2)+'\n')
 (OUT/'mentions.json').write_text(json.dumps(mentions,indent=2)+'\n')
 print(json.dumps({k:v for k,v in summary.items() if k!='sessions'},indent=2))
 for s in sessions:print(s['task'],s['session_id'],s['records'],s['calls'],s['last_seq'],s['terminal_events'],s['unmatched_calls'])

if __name__=='__main__':main()
