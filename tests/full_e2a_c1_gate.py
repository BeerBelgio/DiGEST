"""Explicit native gate: actual Studio37 only, no replacement renderer or fake state."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_stateful_binding as b
import digest_store as s
import digest_recovery as r
import digest_retention as q
from digest_durable import DurableWork
from test_e2a_binding import stage, binding, peak
from test_digest_live import rev, review

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):d.verify_runtime()
    def test_real_stateful_atomic_lifecycle(self):
        with tempfile.TemporaryDirectory(prefix='e2a-c1-native-') as td, patch.object(d,'preview',wraps=d.preview) as render:
            root=Path(td)
            def folder(name):p=root/name;p.mkdir();return p
            def propose(w,level,correction=False):
                before=render.call_count;stage(w,level,correction=correction);self.assertEqual(render.call_count,before)
                p=w.preview(**rev(w));self.assertEqual(render.call_count,before+1)
                self.assertEqual(p['receipt_sha256'],d.digest(d.canonical(p['receipt'])))
                self.assertEqual(d.digest(p['svg']),p['receipt']['d1_receipt']['svg_sha256'])
                self.assertEqual(d.digest(d.canonical(p['state'])),p['receipt']['d1_receipt']['state_sha256'])
                self.assertEqual(d.digest(d.canonical(p['input'])),p['receipt']['d1_receipt']['input_sha256'])
                a=review(w,p);self.assertEqual(render.call_count,before+1);return p,a
            def exact(w,p,a):
                n=render.call_count;x=w.confirm(**a)
                self.assertEqual(x['svg'],p['svg']);self.assertEqual(x['state'],p['state']);self.assertEqual(x['input'],p['input']);self.assertEqual(binding(x),binding(p));self.assertEqual(w.confirm(**a),x);self.assertEqual(render.call_count,n)
                self.assertEqual(s.parse(w._store.path.read_bytes())[0],x);return x
            path=folder('work');w=DurableWork.create_e1(path);p,a=propose(w,0)
            self.assertIsNone(w.current());self.assertFalse((path/'live.json').exists())
            c0=exact(w,p,a);self.assertEqual(peak(c0),0)
            p,a=propose(w,22);c1=exact(w,p,a);self.assertEqual(peak(c1),22);self.assertNotEqual(c0['svg'],c1['svg'])
            raw=(path/'live.json').read_bytes();h=d.digest(raw);origin=w.origin();n=render.call_count
            # Independent process opens and retries exact approval, forbidden to render.
            code='''import json,sys
from pathlib import Path
from unittest.mock import patch
import digest_session as d
from digest_durable import DurableWork
with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
 w=DurableWork.open(sys.argv[1]);x=w.confirm(**json.loads(sys.argv[2]));print(json.dumps({'archive_sha256':d.digest((Path(sys.argv[1])/'live.json').read_bytes()),'receipt_sha256':x['receipt_sha256'],'state_sha256':x['commit_receipt']['state_sha256'],'revision':x['revision']},sort_keys=True))'''
            cp=subprocess.run([sys.executable,'-B','-c',code,str(path),json.dumps(a)],cwd=d.ROOT,check=True,capture_output=True,text=True,timeout=60)
            self.assertEqual(json.loads(cp.stdout),{'archive_sha256':h,'receipt_sha256':c1['receipt_sha256'],'state_sha256':c1['commit_receipt']['state_sha256'],'revision':2})
            w=DurableWork.open(path);self.assertEqual(w.current(),c1)
            for level in (None,22,5):
                with self.assertRaises(ValueError):stage(w,level)
            self.assertEqual(w.current(),c1);self.assertEqual((path/'live.json').read_bytes(),raw);self.assertEqual(render.call_count,n)
            p,a=propose(w,5,True);self.assertEqual(peak(p),22);self.assertEqual(p['input']['nuclei'][0]['observed'],5);self.assertEqual(binding(p)['interpretation'],'EXPLICIT_CORRECTION')
            with patch.object(w._store,'_sync_directory',side_effect=OSError('injected sync uncertainty')):
                with self.assertRaises(s.UncertainCommit):w.confirm(**a)
            self.assertEqual(w.current(),c1);disk=s.parse((path/'live.json').read_bytes())[0];self.assertEqual(binding(disk),binding(p));self.assertEqual(disk['state'],p['state']);self.assertEqual(disk['svg'],p['svg'])
            c2=w.reconcile()['current'];self.assertEqual(c2,disk);self.assertEqual(w.confirm(**a),c2);self.assertEqual(peak(c2),22);self.assertEqual(render.call_count,n+1)
            self.assertEqual(binding(c2)['dataset']['metrics'][0]['value'],5);self.assertIsNone(binding(c2)['watermark']);self.assertEqual(w.origin(),origin)
            fresh=DurableWork.create_e1(folder('independent'));p,a=propose(fresh,5);independent=exact(fresh,p,a);self.assertEqual(peak(independent),5);self.assertEqual(d.canonical(independent['input']),d.canonical(c2['input']));self.assertNotEqual(independent['svg'],c2['svg']);self.assertEqual(independent['revision'],1);self.assertNotEqual(independent['receipt']['work_id'],c2['receipt']['work_id'])
            n=render.call_count;raw=(path/'live.json').read_bytes();h=d.digest(raw)
            cap=r.capture(path,expected_archive_sha256=h);self.assertEqual(cap['archive'],raw);self.assertEqual(cap['receipt']['e1_binding_sha256'],d.digest(d.canonical(binding(c2))))
            backups=folder('backups');r.export_file(raw,backups/'r3.json',expected_sha256=h)
            for method,kwargs in [(r.genesis_fork_plan,{}),(r.e1_fork_plan,{'expected_latest_revision':3})]:
                with self.assertRaises(ValueError):method(raw,expected_sha256=h,revision=2,**kwargs)
            plan=q.plan(backups,[{'name':'r3.json','sha256':h,'pinned':True}])['body'];self.assertEqual(plan['status'],'REVIEW');self.assertEqual(plan['issues'],[]);self.assertFalse(plan['deletion_authorized'])
            retired=root/'retired';path.rename(retired);dest=folder('restored')
            r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=c2['receipt']['work_id'],expected_revision=3,source_retired=True)
            restored=DurableWork.open(dest);self.assertEqual(restored.current(),c2);self.assertEqual(restored.origin(),origin);self.assertEqual((dest/'live.json').read_bytes(),raw);self.assertEqual(render.call_count,n)
            p,a=propose(restored,30);c3=exact(restored,p,a);self.assertEqual(peak(c3),30);self.assertEqual(c3['parent_commit_id'],c2['commit_id']);self.assertEqual(c3['revision'],4);self.assertEqual(restored.origin(),origin)
            self.assertEqual((retired/'live.json').read_bytes(),raw);self.assertEqual((backups/'r3.json').read_bytes(),raw);self.assertEqual(fresh.current(),independent)
            self.assertEqual(render.call_count,5)
            # Old 0.10.0 reader must fail closed on actual new stateful binding.
            baseline=Path(os.environ['E2A_BASELINE'])
            env=dict(os.environ,PYTHONPATH=str(baseline),PYTHONDONTWRITEBYTECODE='1')
            cp=subprocess.run([sys.executable,'-B','-c',"import sys;from pathlib import Path;import digest_store as s\ntry:s.parse(Path(sys.argv[1]).read_bytes())\nexcept ValueError:print('OLD_READER_REJECTS')\nelse:raise AssertionError('Old reader accepted new stateful binding')",str(dest/'live.json')],cwd=baseline,env=env,check=True,capture_output=True,text=True,timeout=60)
            self.assertEqual(cp.stdout.strip(),'OLD_READER_REJECTS')
            print('E2A_C1_NATIVE_EVIDENCE',json.dumps({'actual_previews':render.call_count,'revisions':[c0['revision'],c1['revision'],c2['revision'],c3['revision']],'peaks':[peak(x) for x in (c0,c1,c2,c3)],'independent_peak':peak(independent),'corrected_same_input':True,'distinct_svg':True,'exact_recovery':True,'reopen_fresh_process':True,'post_replace_reconcile':True,'old_reader_rejects':True,'retention':'REVIEW','fork':'HOLD','publication_authorized':False},sort_keys=True),flush=True)
