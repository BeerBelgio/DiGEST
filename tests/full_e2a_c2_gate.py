"""Native C2 gate: actual Studio37 only, exact historical fork without renderer call."""
from pathlib import Path
import json, tempfile, unittest, os, sys, subprocess
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_retention as q
import digest_stateful_binding as b
import digest_origin as g
from digest_durable import DurableWork
from test_e2a_binding import stage,peak,binding
from test_digest_live import rev,review

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):d.verify_runtime()
    def test_artistic_continuity(self):
        with tempfile.TemporaryDirectory(prefix='e2a-c2-native-') as td, patch.object(d,'preview',wraps=d.preview) as render:
            root=Path(td)
            def folder(name):p=root/name;p.mkdir();return p
            def raw(w):return w._store.path.read_bytes()
            def exact(w,p,a):
                n=render.call_count;x=w.confirm(**a)
                for key in ('svg','state','input','receipt'):self.assertEqual(x[key],p[key])
                self.assertEqual(w.confirm(**a),x);self.assertEqual(render.call_count,n);self.assertEqual(s.parse(raw(w))[0],x);return x
            def commit(w,v,correction=False):
                n=render.call_count;stage(w,v,correction=correction);self.assertEqual(render.call_count,n)
                p=w.preview(**rev(w));self.assertEqual(render.call_count,n+1);return exact(w,p,review(w,p))
            parent=DurableWork.create_e1(folder('root'));initial=commit(parent,0);self.assertEqual(peak(initial),0);x=commit(parent,22);y=commit(parent,30);self.assertEqual((peak(x),peak(y)),(22,30));parent_raw=raw(parent);h=d.digest(parent_raw)
            fpath=folder('fork');f=DurableWork.create_e2a_fork(fpath,parent_raw,expected_sha256=h,revision=2,expected_latest_revision=3)
            n=render.call_count;self.assertIsNone(f.current());self.assertIsNone(f.origin());self.assertFalse(f._store.path.exists())
            p=f.preview(**rev(f));a=review(f,p);self.assertEqual(render.call_count,n)
            self.assertNotEqual(p['receipt']['work_id'],x['receipt']['work_id']);self.assertEqual(b.historical_binding(binding(p)),binding(x))
            f1=exact(f,p,a);self.assertEqual(f1['revision'],1);self.assertEqual(peak(f1),22)
            for k in ('session','svg','state','input'):self.assertEqual(f1[k],x[k])
            self.assertEqual(raw(parent),parent_raw);fork1_raw=raw(f);origin=f.origin();self.assertEqual(origin['intent']['e2a_fork']['artistic_floor'],b.floor(x['state']));self.assertEqual(origin['intent']['source']['source_revision'],2)
            # New process must open and retry with no renderer call.
            code="""import json,sys
from pathlib import Path
from unittest.mock import patch
import digest_session as d
from digest_durable import DurableWork
with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
 w=DurableWork.open(sys.argv[1]);x=w.confirm(**json.loads(sys.argv[2]));print(json.dumps({'archive_sha256':d.digest((Path(sys.argv[1])/'live.json').read_bytes()),'receipt_sha256':x['receipt_sha256'],'state_sha256':x['commit_receipt']['state_sha256'],'revision':x['revision']},sort_keys=True))"""
            cp=subprocess.run([sys.executable,'-B','-c',code,str(fpath),json.dumps(a)],cwd=d.ROOT,check=True,capture_output=True,text=True,timeout=60)
            self.assertEqual(json.loads(cp.stdout),{'archive_sha256':d.digest(fork1_raw),'receipt_sha256':f1['receipt_sha256'],'state_sha256':f1['commit_receipt']['state_sha256'],'revision':1})
            f=DurableWork.open(fpath);self.assertEqual(f.current(),f1);self.assertEqual(render.call_count,n)
            z=commit(parent,40);self.assertEqual(peak(z),40);self.assertEqual(f.current(),f1);parent_final=raw(parent)
            f2=commit(f,5,True);self.assertEqual(peak(f2),22);self.assertEqual(f2['input']['nuclei'][0]['observed'],5);self.assertEqual(binding(f2)['interpretation'],'EXPLICIT_CORRECTION')
            f3=commit(f,25);self.assertEqual(peak(f3),25);self.assertEqual(peak(parent.current()),40);self.assertEqual(raw(parent),parent_final);self.assertEqual(f.origin(),origin)
            fraw=raw(f);fh=d.digest(fraw);self.assertEqual(s.parse(fraw)[1]['revision'],2);self.assertEqual(render.call_count,6)
            # Immutable origin survives expiration of R1, backup, restore and reopen.
            receipt=r.capture(fpath,expected_archive_sha256=fh)['receipt'];self.assertEqual(receipt['fork_continuity_sha256'],g.sha(origin['intent']['e2a_fork']))
            backups=folder('backups');rows=[]
            for name,data in [('root-r3.json',parent_raw),('root-r4.json',parent_final),('fork-r1.json',fork1_raw),('fork-r3.json',fraw)]:
                h=d.digest(data);r.export_file(data,backups/name,expected_sha256=h);rows.append({'name':name,'sha256':h,'pinned':False})
            before={p.name:p.read_bytes() for p in backups.iterdir()};plan=q.plan(backups,rows)['body'];self.assertEqual(plan['status'],'REVIEW');self.assertEqual(plan['issues'],[]);self.assertFalse(plan['deletion_authorized']);self.assertEqual(before,{p.name:p.read_bytes() for p in backups.iterdir()})
            fpath.rename(root/'retired');dest=folder('restored');r.restore_copy(fraw,dest,expected_sha256=fh,expected_work_id=f3['receipt']['work_id'],expected_revision=3,source_retired=True)
            restored=DurableWork.open(dest);self.assertEqual(restored.current(),f3);self.assertEqual(restored.origin(),origin);self.assertEqual(raw(restored),fraw);self.assertEqual(render.call_count,6)
            with self.assertRaises(ValueError):r.e2a_fork_plan(fraw,expected_sha256=fh,revision=2,expected_latest_revision=3)
            baseline=Path(os.environ['E2A_BASELINE']);env=dict(os.environ,PYTHONPATH=str(baseline),PYTHONDONTWRITEBYTECODE='1')
            cp=subprocess.run([sys.executable,'-B','-c',"import sys;from pathlib import Path;import digest_store as s\ntry:s.parse(Path(sys.argv[1]).read_bytes())\nexcept ValueError:print('OLD_READER_REJECTS')\nelse:raise AssertionError('Old reader accepted new stateful fork')",str(dest/'live.json')],cwd=baseline,env=env,check=True,capture_output=True,text=True,timeout=60);self.assertEqual(cp.stdout.strip(),'OLD_READER_REJECTS')
            print('E2A_C2_NATIVE_EVIDENCE',json.dumps({'actual_previews':render.call_count,'historical_fork_renders':0,'parent_peaks':[0,22,30,40],'fork_peaks':[22,22,25],'exact_historical_artifacts':True,'exact_recovery':True,'fresh_process':True,'origin_after_r1_expires':True,'retention':'REVIEW','nested_fork':'HOLD','old_reader_rejects':True,'publication_authorized':False},sort_keys=True),flush=True)
