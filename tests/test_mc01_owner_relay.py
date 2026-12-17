"""Run the exact relay locator step with a fake GET-only gh, no credentials."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
WF=ROOT/'.github/workflows/mc01-owner-release-relay.yml'
RUN=dict(id=50000000001,workflow_id=453830964,path='.github/workflows/mc01-controlled-receipt.yml',
         event='release',status='completed',conclusion='success',run_attempt=1,
         head_sha='a'*40,actor={'id':310602177},triggering_actor={'id':310602177},
         repository={'id':1472046653},head_repository={'id':1472046653})
EVENT=dict(action='completed',repository={'id':1472046653,'full_name':'BeerBelgio/DiGEST'},workflow_run=RUN)

def step():
    lines=WF.read_text().splitlines()
    start=lines.index('        id: locator')
    start=lines.index('        run: |',start)+1
    end=start
    while end<len(lines) and (lines[end].startswith('          ') or not lines[end]):
        end+=1
    return '\n'.join(x[10:] for x in lines[start:end])+'\n'

class Relay(unittest.TestCase):
    def execute(self,event,readback):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'event').write_text(json.dumps(event));(p/'readback').write_text(json.dumps(readback))
            gh=p/'gh'
            gh.write_text('#!/bin/bash\nset -euo pipefail\ntest "$#" = 4\ntest "$1" = api\ntest "$2" = --method\ntest "$3" = GET\ntest "$4" = repos/BeerBelgio/DiGEST/actions/runs/50000000001\ncat "$RUNNER_TEMP/readback"\n')
            gh.chmod(0o700)
            env=dict(PATH=str(p)+':'+os.environ['PATH'],RUNNER_TEMP=tmp,GITHUB_EVENT_PATH=str(p/'event'),
                     GITHUB_OUTPUT=str(p/'output'))
            result=subprocess.run(['/bin/bash','-c',step()],env=env,capture_output=True,text=True,timeout=10)
            notice=json.loads((p/'owner-relay-notice.json').read_text()) if (p/'owner-relay-notice.json').exists() else None
            output=(p/'output').read_text() if (p/'output').exists() else ''
            return result,notice,output
    def test_exact_native_notice(self):
        r,n,out=self.execute(EVENT,RUN)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(n,dict(ref='main',inputs=dict(source='1472046653',kind='milestone-owner',native='50000000001')))
        self.assertEqual(out,'dispatch=yes\n')
    def test_wrong_original(self):
        changes=[dict(workflow_id=1),dict(path='other'),dict(event='workflow_dispatch'),
                 dict(status='in_progress'),dict(conclusion='failure'),dict(run_attempt=2),
                 dict(actor={'id':1}),dict(triggering_actor={'id':1}),dict(repository={'id':1}),
                 dict(head_repository={'id':1}),dict(head_sha='not-a-sha'),dict(id='bad;command')]
        for c in changes:
            with self.subTest(c=c):
                e=deepcopy(EVENT);e['workflow_run'].update(c)
                r,n,out=self.execute(e,RUN);self.assertNotEqual(r.returncode,0);self.assertIsNone(n);self.assertEqual(out,'')
    def test_wrong_outer_event(self):
        for c in [dict(action='requested'),dict(repository={'id':1,'full_name':'BeerBelgio/DiGEST'})]:
            r,n,out=self.execute(dict(EVENT,**c),RUN)
            self.assertNotEqual(r.returncode,0);self.assertIsNone(n);self.assertEqual(out,'')
    def test_readback_drift(self):
        for c in [dict(run_attempt=2),dict(head_sha='b'*40),dict(conclusion='failure'),dict(actor={'id':1})]:
            r,n,out=self.execute(EVENT,dict(RUN,**c))
            self.assertNotEqual(r.returncode,0);self.assertIsNone(n);self.assertEqual(out,'')
    def test_privileged_workflow_shape(self):
        raw=WF.read_text()
        self.assertIn("vars.MC01_OWNER_RELAY_ENABLED == 'yes'",raw)
        self.assertIn('environment: recovery-source-notification',raw)
        self.assertNotIn('actions/checkout',raw)
        self.assertNotIn('permission-contents: write',raw)
        self.assertIn('repositories: DataBrag',raw)
        self.assertIn('permission-actions: write',raw)
        self.assertEqual(raw.count('gh api --method POST'),1)
        self.assertIn('repos/BeerBelgio/DataBrag/actions/workflows/recovery-intake.yml/dispatches',raw)
if __name__=='__main__':unittest.main()
