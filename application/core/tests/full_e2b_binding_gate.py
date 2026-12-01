"""Native fixed mapping lifecycle: actual renderers; no publishing, no edits."""
from copy import deepcopy
from pathlib import Path
import json,os,subprocess,sys,tempfile,unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_mapping_binding as m
from digest_durable import DurableWork
from test_digest_live import rev,review
from test_e2b_binding import bound,changed,stage,propose
import test_e2b_mapping as fixture_module

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):d.verify_runtime()
    def test_fixed_mapping_lifecycle(self):
        fixture=fixture_module.Mapping();fixture.setUp();view,bars,studio=fixture.view,fixture.p,fixture.studio();original=deepcopy((view,bars,studio))
        with tempfile.TemporaryDirectory(prefix='e2b-native-') as td,patch.object(d,'preview',wraps=d.preview) as render:
            root=Path(td)
            def folder(name):p=root/name;p.mkdir();return p
            def raw(w):return w._store.path.read_bytes()
            def commit(w,v,p,correction=False):
                n=render.call_count;out,a=propose(w,v,p,correction);self.assertEqual(render.call_count,n+1)
                x=w.confirm(**a);self.assertEqual(w.confirm(**a),x);self.assertEqual(render.call_count,n+1)
                for key in ('svg','state','input','receipt'):self.assertEqual(x[key],out[key])
                self.assertEqual(s.parse(raw(w))[0],x);self.assertEqual(bound(x)['preset'],p);self.assertEqual(bound(x)['dataset'],v);self.assertTrue(x['svg'].startswith(b'<?xml'))
                return x,a
            bw=DurableWork.create_e2b(folder('bars'),preset=bars,source_instance=view['source']['instance']);sw=DurableWork.create_e2b(folder('studio'),preset=studio,source_instance=view['source']['instance'])
            x,_=commit(bw,view,bars);y,_=commit(sw,view,studio);self.assertEqual(bound(x)['plan']['dataset_sha256'],bound(y)['plan']['dataset_sha256']);self.assertIsNone(x['state']);self.assertEqual(y['input']['nuclei'][0]['observed'],5);self.assertEqual(y['input']['nuclei'][0]['cycles'],2)
            pins=(bw.origin()['intent']['e2b_pin'],sw.origin()['intent']['e2b_pin']);self.assertEqual(pins,(m.pin(bars,view['source']['instance']),m.pin(studio,view['source']['instance'])))
            bw=DurableWork.open(root/'bars');sw=DurableWork.open(root/'studio');self.assertEqual(bw.current(),x);self.assertEqual(sw.current(),y)
            for w,p in ((bw,bars),(sw,studio)):
                before=raw(w);alternate=deepcopy(p);alternate['revision']+=1
                with self.assertRaises(ValueError):stage(w,view,alternate)
                self.assertEqual(raw(w),before)
            with self.assertRaises(ValueError):stage(sw,changed(view,None),studio)
            bx,ba=commit(bw,changed(view,7),bars);self.assertEqual(bound(bx)['plan']['resolved'][0]['mapped'],14);self.assertIsNone(bound(bx)['plan']['resolved'][1]['mapped'])
            sy,_=commit(sw,changed(view,22,4),studio);before=raw(sw)
            with self.assertRaises(ValueError):stage(sw,view,studio)
            self.assertEqual(raw(sw),before)
            sz,sa=commit(sw,view,studio,True);peak=lambda z:z['state']['projects']['lab-nucleus-00']['evidence_peak'];self.assertEqual([peak(z) for z in (y,sy,sz)],[5,22,22]);self.assertEqual(sz['input']['nuclei'][0]['observed'],5);self.assertEqual(sz['input']['nuclei'][0]['cycles'],2);self.assertEqual(bound(sz)['interpretation'],'EXPLICIT_CORRECTION');self.assertNotEqual(y['svg'],sz['svg']);self.assertEqual(s.parse(raw(sw))[1]['revision'],2);self.assertEqual(sw.origin()['intent']['e2b_pin'],pins[1])
            for name,w,last,approval,pin in [('bars',bw,bx,ba,pins[0]),('studio',sw,sz,sa,pins[1])]:
                data=raw(w);h=d.digest(data);dst=folder(name+'-restore');r.restore_copy(data,dst,expected_sha256=h,expected_work_id=last['receipt']['work_id'],expected_revision=last['revision'],source_retired=True)
                restored=DurableWork.open(dst);self.assertEqual(restored.current(),last);self.assertEqual(restored.origin()['intent']['e2b_pin'],pin);self.assertEqual(raw(restored),data)
                code="""import json,sys
from pathlib import Path
from unittest.mock import patch
import digest_session as d
from digest_durable import DurableWork
with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
 w=DurableWork.open(sys.argv[1]);x=w.confirm(**json.loads(sys.argv[2]));print(json.dumps({'archive_sha256':d.digest((Path(sys.argv[1])/'live.json').read_bytes()),'receipt_sha256':x['receipt_sha256'],'revision':x['revision']},sort_keys=True))"""
                cp=subprocess.run([sys.executable,'-B','-c',code,str(dst),json.dumps(approval)],cwd=d.ROOT,capture_output=True,text=True,check=True,timeout=60)
                self.assertEqual(json.loads(cp.stdout),{'archive_sha256':h,'receipt_sha256':last['receipt_sha256'],'revision':last['revision']})
                baseline=Path(os.environ['E2B_BASELINE']);env=dict(os.environ,PYTHONPATH=str(baseline),PYTHONDONTWRITEBYTECODE='1')
                cp=subprocess.run([sys.executable,'-B','-c',"import sys;from pathlib import Path;import digest_store as s\ntry:s.parse(Path(sys.argv[1]).read_bytes())\nexcept ValueError:print('OLD_READER_REJECTS')\nelse:raise AssertionError('Old reader accepted fixed mapping')",str(dst/'live.json')],cwd=baseline,env=env,capture_output=True,text=True,check=True,timeout=60);self.assertEqual(cp.stdout.strip(),'OLD_READER_REJECTS')
            self.assertEqual(render.call_count,5);self.assertEqual((view,bars,studio),original)
            print('E2B_BINDING_NATIVE_EVIDENCE',json.dumps({'actual_previews':5,'bars_revisions':2,'studio_revisions':3,'studio_peaks':[5,22,22],'same_dataset_genesis':True,'preset_origin_pinned':True,'preset_change_rejected':True,'missing_hold':True,'exact_recovery_both':True,'fresh_process_both':True,'old_reader_rejects_both':True,'preset_unchanged':True,'publication_authorized':False},sort_keys=True),flush=True)
