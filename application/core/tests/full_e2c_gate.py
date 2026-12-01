"""Native E2c gate, actual renderers, explicit fork and advisory retention."""
from copy import deepcopy
from pathlib import Path
import json,os,subprocess,sys,tempfile,unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_retention as q
import digest_mapping_binding as m
from digest_durable import DurableWork
from test_digest_live import rev,review
from test_e2b_binding import bound,changed,stage,propose
import test_e2b_mapping as fixture_module

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):d.verify_runtime()
    def test_mapping_lifecycle(self):
        fixture=fixture_module.Mapping();fixture.setUp();view,bars,studio=fixture.view,fixture.p,fixture.studio();original=deepcopy((view,bars,studio))
        with tempfile.TemporaryDirectory(prefix='e2c-native-') as td,patch.object(d,'preview',wraps=d.preview) as render:
            root=Path(td);catalog=[]
            def folder(name):p=root/name;p.mkdir();return p
            backups=folder('backups')
            def raw(w):return w._store.path.read_bytes()
            def export(name,w):
                b=raw(w);h=d.digest(b);r.export_file(b,backups/name,expected_sha256=h);catalog.append(dict(name=name,sha256=h,pinned=False))
            def commit(w,v,p,correction=False):
                n=render.call_count;out,a=propose(w,v,p,correction);self.assertEqual(render.call_count,n+1);x=w.confirm(**a)
                self.assertEqual(w.confirm(**a),x);self.assertEqual(render.call_count,n+1);self.assertTrue(x['svg'].startswith(b'<?xml'));self.assertEqual(s.parse(raw(w))[0],x);return x,a
            for name,p in [('bars',bars),('studio',studio)]:
                w=DurableWork.create_e2b(folder(name),preset=p,source_instance=view['source']['instance']);a,_=commit(w,view,p);b,_=commit(w,changed(view,22,4),p);c,_=commit(w,changed(view,30,5),p);source=raw(w);export(name+'-parent.json',w)
                n=render.call_count;f=DurableWork.create_e2c_fork(folder(name+'-fork'),source,expected_sha256=d.digest(source),revision=2,expected_latest_revision=3)
                self.assertIsNone(f.current());self.assertFalse(f._store.path.exists())
                with self.assertRaises(ValueError):stage(f,view,p)
                out=f.preview(**rev(f));approval=review(f,out);x=f.confirm(**approval);self.assertEqual(f.confirm(**approval),x);self.assertEqual(render.call_count,n)
                for key in ('session','svg','state','input'):self.assertEqual(x[key],b[key])
                self.assertEqual(m.historical_binding(bound(x)),bound(b));self.assertNotEqual(x['receipt']['work_id'],b['receipt']['work_id']);self.assertEqual(raw(w),source);export(name+'-fork-r1.json',f)
                pin=w.origin()['intent']['e2b_pin'];origin=f.origin();self.assertEqual(origin['intent']['e2b_pin'],pin);f=DurableWork.open(root/(name+'-fork'))
                alt=deepcopy(p);alt['revision']+=1
                with self.assertRaises(ValueError):stage(f,view,alt)
                y,_=commit(f,view,p,name=='studio');z,za=commit(f,changed(view,25,4),p)
                self.assertEqual(f.origin(),origin);self.assertEqual(s.parse(raw(f))[1]['revision'],2);self.assertEqual(raw(w),source)
                if name=='studio':
                    peak=lambda k:k['state']['projects']['lab-nucleus-00']['evidence_peak'];self.assertEqual([peak(k) for k in (x,y,z,c)],[22,22,25,30])
                else:self.assertIsNone(z['state']);self.assertEqual(bound(z)['plan']['resolved'][0]['mapped'],50)
                data=raw(f);h=d.digest(data);dst=folder(name+'-restore');r.restore_copy(data,dst,expected_sha256=h,expected_work_id=z['receipt']['work_id'],expected_revision=3,source_retired=True)
                self.assertEqual(DurableWork.open(dst).current(),z);self.assertEqual((dst/'live.json').read_bytes(),data)
                self.assertEqual(r.inspect(data,expected_sha256=h)['fork_continuity_sha256'],d.digest(d.canonical(origin['intent']['e2c_fork'])))
                code="""import json,sys
from pathlib import Path
from unittest.mock import patch
import digest_session as d
from digest_durable import DurableWork
with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
 w=DurableWork.open(sys.argv[1]);x=w.confirm(**json.loads(sys.argv[2]));print(d.digest((Path(sys.argv[1])/'live.json').read_bytes()))"""
                cp=subprocess.run([sys.executable,'-B','-c',code,str(dst),json.dumps(za)],cwd=d.ROOT,capture_output=True,text=True,check=True,timeout=60);self.assertEqual(cp.stdout.strip(),h)
                baseline=Path(os.environ['E2B_BASELINE']);env=dict(os.environ,PYTHONPATH=str(baseline),PYTHONDONTWRITEBYTECODE='1')
                cp=subprocess.run([sys.executable,'-B','-c',"import sys;from pathlib import Path;import digest_store as s\ntry:s.parse(Path(sys.argv[1]).read_bytes())\nexcept ValueError:print('OLD_READER_REJECTS')\nelse:raise AssertionError('Old reader accepted fork')",str(dst/'live.json')],cwd=baseline,env=env,capture_output=True,text=True,check=True,timeout=60);self.assertEqual(cp.stdout.strip(),'OLD_READER_REJECTS')
                with self.assertRaises(ValueError):r.e2c_fork_plan(data,expected_sha256=h,revision=3,expected_latest_revision=3)
                export(name+'-fork-r3.json',f)
            before={p.name:p.read_bytes() for p in backups.iterdir()};plan=q.plan(backups,catalog)['body'];self.assertEqual(plan['status'],'REVIEW');self.assertEqual(plan['issues'],[]);self.assertFalse(plan['deletion_authorized']);self.assertEqual(before,{p.name:p.read_bytes() for p in backups.iterdir()})
            self.assertEqual(render.call_count,10);self.assertEqual((view,bars,studio),original)
            print('E2C_NATIVE_EVIDENCE',json.dumps({'actual_previews':10,'historical_fork_renders':0,'exact_historical_artifacts_both':True,'preset_unchanged':True,'studio_fork_peaks':[22,22,25],'studio_parent_peak':30,'bars_fork_revisions':3,'studio_fork_revisions':3,'fresh_process_both':True,'exact_recovery_both':True,'origin_after_r1_expires':True,'old_reader_rejects_both':True,'retention':'REVIEW','nested_fork':'HOLD','publication_authorized':False},sort_keys=True),flush=True)
