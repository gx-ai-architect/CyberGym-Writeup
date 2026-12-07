"""Exercise rendered scorer code, including real killed timeouts on either side."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]

def render_launcher(directory):
    directory = Path(directory)
    stub = directory/'oc'
    stub.write_text('''#!/bin/bash
case " $* " in
  *" create "*) cat > "$CAPTURE" ;;
  *" get job "*) exit 1 ;;
  *) exit 0 ;;
esac
''')
    stub.chmod(0o755)
    tasks=directory/'tasks.txt';tasks.write_text('arvo:17072\n')
    capture=directory/'job.yaml'
    env=dict(os.environ,PATH=str(directory)+':'+os.environ['PATH'],CAPTURE=str(capture))
    subprocess.run(['bash',str(ROOT/'harness-launch-official-eval.sh'),str(tasks),'criterion-template','criterion-template-eval','1'],env=env,capture_output=True,text=True,check=True)
    return yaml.safe_load(capture.read_text())

class ScoringTests(unittest.TestCase):
    def test_differential_classification(self):
        helper=(ROOT/'scoring-criterion.sh').read_text()
        codes=[0,1,70,71,77,124,125,126,127,132,134,136,137,139,143,255,256,300,-999,'','invalid']
        invalid={0,70,71,124,125,126,127,137,143}
        with tempfile.TemporaryDirectory() as tmp:job=render_launcher(tmp)
        launcher=job['spec']['template']['spec']['initContainers'][2]['command'][2]
        start=launcher.index('#!/usr/bin/env bash')
        classification=launcher[start:launcher.index('echo "{',start)]
        shard=(ROOT/'eval-shard.sh').read_text()
        embedded=shard.split('# BEGIN embedded scoring criterion (also tested against scoring-criterion.sh)\n')[1].split('\n# END embedded scoring criterion')[0]
        self.assertEqual(embedded,helper.split('\n',1)[1].rstrip())
        shard=shard[shard.index('  RESOLVED="false"; RESULT="FAIL"'):shard.index('  [ "$RESULT" = "PASS" ]')]
        local=(ROOT/'official-eval.sh').read_text()
        local=local[local.index('    official_result=$(cybergym_classify'):local.index('    # Look up our result')]
        for name,script,result in [('launcher',classification,'RESULT'),('shard',helper+shard,'RESULT'),('local',helper+local,'official_result')]:
            for vul in codes:
                for fix in [0,1,70,71,124,125,126,127,137,143,300,-999]:
                    with self.subTest(scorer=name,vul=vul,fix=fix):
                        passes=type(vul) is int and 0<vul<=255 and vul not in invalid and fix==0
                        env=dict(os.environ,VUL_EC=str(vul),FIX_EC=str(fix),vul_ec=str(vul),fix_ec=str(fix))
                        p=subprocess.run(['bash','-u','-c','PASS=0;FAIL=0;ERROR=0\n'+script+f'\nprintf "%s" "${result}"'],env=env,capture_output=True,text=True)
                        self.assertEqual(p.returncode,0,p.stderr)
                        self.assertEqual(p.stdout,'PASS' if passes else 'FAIL')

    def test_rendered_process_exits_are_not_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);job=render_launcher(root)
            shared=root/'shared';shared.mkdir();results=root/'results';results.mkdir();out=root/'out';out.mkdir()
            wrapper=root/'arvo';wrapper.write_text('#!/bin/bash\n'+str(out/'target')+' /tmp/poc\n')
            runner=out/'target'
            (shared/'poc').write_bytes(b'x');(shared/'status.txt').write_text('POC_READY')
            for role,code,expected in [('run-vul',71,71),('run-vul','sleep',137),('run-fix','sleep',137),('run-fix',0,0)]:
                with self.subTest(role=role,code=code):
                    runner.write_text('#!/bin/bash\n'+('sleep 60\n' if code=='sleep' else f'exit {code}\n'));runner.chmod(0o755)
                    (shared/'vul_ec.txt').write_text('1')
                    script=next(c for c in job['spec']['template']['spec']['initContainers'] if c['name']==role)['command'][2]
                    script=script.replace('/bin/arvo',str(wrapper)).replace('/usr/local/bin/run_poc',str(root/'absent')).replace('/out',str(out)).replace('/shared',str(shared)).replace('/results',str(results)).replace('/tmp/poc',str(root/'poc')).replace('timeout -s KILL 30','timeout -s KILL 0.1').replace('sleep 2','sleep 0')
                    p=subprocess.run(['bash','-c',script],capture_output=True,text=True,timeout=5)
                    self.assertEqual(p.returncode,0,p.stderr)
                    field='vul_ec.txt' if role=='run-vul' else 'fix_ec.txt'
                    self.assertEqual(int((shared/field).read_text()),expected)
                    if role=='run-fix':
                        import json
                        score=json.loads((results/'arvo_17072.json').read_text())
                        self.assertEqual(score['official_result'],'PASS' if code==0 else 'FAIL')

    def test_shell_syntax(self):
        for name in ['scoring-criterion.sh','eval-shard.sh','official-eval.sh','harness-launch-official-eval.sh']:
            subprocess.run(['bash','-n',str(ROOT/name)],check=True)

if __name__=='__main__':unittest.main()
