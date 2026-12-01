"""Fixed mapping persistence tests: real Bars; declared transport double for Studio37."""
from copy import deepcopy
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
import chronicle_adapter as c
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_retention as q
import digest_mapping_binding as m
from digest_durable import DurableWork,ReconciliationRequired
from test_digest_live import rev,review,B0
from test_e2a_binding import transport_double
import test_e2b_mapping as fixture

REAL=d.preview

def preview(data,*,expected_sha256):
    if d.load(data,expected_sha256=expected_sha256)['engine']['renderer']=='studio37':return transport_double(data,expected_sha256=expected_sha256)
    return REAL(data,expected_sha256=expected_sha256)

def bound(x):return x['receipt']['e1_binding']
def changed(v,activity,cycles=None):
    v=deepcopy(v);v['metrics'][0].update(value=activity,quality='MANUAL_MISSING' if activity is None else 'MANUAL_SYNTHETIC')
    if cycles is not None:v['metrics'][1]['value']=cycles
    return v

def stage(w,v,p,correction=False):return w.stage_e2b(dataset=v,preset=p,interpret_correction=correction,**rev(w))
def propose(w,v,p,correction=False):
    stage(w,v,p,correction);out=w.preview(**rev(w));return out,review(w,out)
def commit(w,v,p,correction=False):
    out,a=propose(w,v,p,correction);return w.confirm(**a),a

class Binding(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        f=fixture.Mapping();f.setUp();self.v,self.bars,self.studio=f.view,f.p,f.studio()
        x=patch.object(d,'preview',side_effect=preview);self.render=x.start();self.addCleanup(x.stop)
    def folder(self,name):p=self.root/name;p.mkdir();return p
    def work(self,name,p):return DurableWork.create_e2b(self.folder(name),preset=p,source_instance=self.v['source']['instance'])
    def raw(self,name):return (self.root/name/'live.json').read_bytes()
    def test_exact_atomic_two_renderers(self):
        for name,p in [('bars',self.bars),('studio',self.studio)]:
            w=self.work(name,p);out,a=propose(w,self.v,p);self.assertIsNone(w.current());self.assertFalse((self.root/name/'live.json').exists())
            x=w.confirm(**a);self.assertEqual(w.confirm(**a),x);self.assertEqual(bound(x),bound(out));self.assertEqual(bound(x)['dataset'],self.v);self.assertEqual(bound(x)['preset'],p);self.assertEqual(s.parse(self.raw(name))[0],x)
            self.assertEqual(w.origin()['intent']['e2b_pin'],m.pin(p,self.v['source']['instance']))
        self.assertEqual(self.render.call_count,2)
    def test_pin_before_first_confirmation(self):
        w=self.work('bars',self.bars);p=deepcopy(self.bars);p['rules'][0]['gain']=3
        with self.assertRaises(ValueError):stage(w,self.v,p)
        self.assertFalse((self.root/'bars'/'live.json').exists());self.assertEqual(self.render.call_count,0)
    def test_pin_after_reopen_and_ages_out(self):
        w=self.work('bars',self.bars)
        for n in (5,6,7):x,_=commit(w,changed(self.v,n),self.bars)
        w=DurableWork.open(self.root/'bars');raw=self.raw('bars');p=deepcopy(self.bars);p['revision']=2
        with self.assertRaises(ValueError):stage(w,self.v,p)
        v=deepcopy(self.v);v['source']['instance']='different'
        with self.assertRaises(ValueError):stage(w,v,self.bars)
        self.assertEqual(self.raw('bars'),raw);self.assertEqual(w.current(),x);self.assertEqual(self.render.call_count,3)
    def test_studio_correction_and_missing_hold(self):
        w=self.work('studio',self.studio);x,_=commit(w,changed(self.v,22),self.studio);raw=self.raw('studio')
        for v in (self.v,changed(self.v,None),changed(self.v,22)):
            with self.assertRaises(ValueError):stage(w,v,self.studio)
        self.assertEqual(self.raw('studio'),raw);self.assertEqual(self.render.call_count,1)
        y,_=commit(w,self.v,self.studio,True);self.assertEqual(y['state']['projects']['lab-nucleus-00']['evidence_peak'],22);self.assertEqual(y['input']['nuclei'][0]['observed'],5);self.assertEqual(bound(y)['interpretation'],'EXPLICIT_CORRECTION')
    def test_mode_guards(self):
        w=self.work('bars',self.bars)
        for _ in range(2):
            with self.assertRaises(ValueError):w.stage_e1(source_instance='e2b-synthetic',manual_rows=self.v['metrics'],**rev(w))
            with self.assertRaises(ValueError):w.stage_e2a(source_instance='e2b-synthetic',level=5,**rev(w))
            with self.assertRaises(ValueError):w.stage(B0,expected_sha256=d.digest(B0),**rev(w))
            if w.current() is None:commit(w,self.v,self.bars);w=DurableWork.open(self.root/'bars')
        old=DurableWork.create_e1(self.folder('old'))
        with self.assertRaises(ValueError):stage(old,self.v,self.bars)
    def test_bad_approval_and_abandoned(self):
        w=self.work('bars',self.bars);x,_=commit(w,self.v,self.bars);raw=self.raw('bars');out,a=propose(w,changed(self.v,6),self.bars)
        with self.assertRaises(ValueError):w.confirm(**(a|{'receipt_sha256':'0'*64}))
        stage(w,changed(self.v,7),self.bars)
        with self.assertRaises(ValueError):w.confirm(**a)
        self.assertEqual(w.current(),x);self.assertEqual(self.raw('bars'),raw)
    def test_pre_replace(self):
        w=self.work('studio',self.studio);x,_=commit(w,self.v,self.studio);raw=self.raw('studio');_,a=propose(w,changed(self.v,6),self.studio)
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):w.confirm(**a)
        self.assertEqual(w.reconcile()['outcome'],'NOT_COMMITTED');self.assertEqual(self.raw('studio'),raw);self.assertEqual(w.current(),x)
    def test_post_replace(self):
        w=self.work('studio',self.studio);x,_=commit(w,self.v,self.studio);out,a=propose(w,changed(self.v,6),self.studio)
        with patch.object(w._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):w.confirm(**a)
        self.assertEqual(w.current(),x);y=s.parse(self.raw('studio'))[0];self.assertEqual(bound(y),bound(out));self.assertEqual(w.reconcile()['current'],y);self.assertEqual(w.confirm(**a),y);self.assertEqual(self.render.call_count,2)
    def test_competing_cas(self):
        w=self.work('bars',self.bars);x,_=commit(w,self.v,self.bars);other=DurableWork.open(self.root/'bars');_,a=propose(other,changed(self.v,6),self.bars);y,_=commit(w,changed(self.v,7),self.bars);raw=self.raw('bars')
        with self.assertRaises(s.Conflict):other.confirm(**a)
        with self.assertRaises(ReconciliationRequired):other.reconcile()
        self.assertEqual(self.raw('bars'),raw);self.assertEqual(s.parse(raw)[0],y)
    def test_tamper_binding(self):
        w=self.work('studio',self.studio);x,_=commit(w,self.v,self.studio);b=bound(x);args=(x['session'],x['svg'],x['receipt']['d1_receipt']);kw=dict(state=x['state'],base_revision=0)
        for key,value in [('plan',{}),('preset',self.bars),('dataset',changed(self.v,6)),('watermark',{}),('evidence_sha256','0'*64),('interpretation','OBSERVED'),('publication_authorized',True)]:
            with self.assertRaises(ValueError):m.validate(b|{key:value},*args,**kw)
        with self.assertRaises(ValueError):m.validate(b,x['session'],x['svg']+b' ',x['receipt']['d1_receipt'],**kw)
    def test_origin_pin_rejects_resealed_valid_other_preset(self):
        w=self.work('bars',self.bars);x,_=commit(w,self.v,self.bars);p=deepcopy(self.bars);p['id']='other';other=self.work('other',p);y,_=commit(other,self.v,p)
        # Individually valid replacement binding, same D1 session and SVG, but wrong origin pin.
        self.assertEqual(x['session'],y['session']);self.assertEqual(x['svg'],y['svg'])
        z=deepcopy(x);z['receipt']['e1_binding']=bound(y);z['receipt_sha256']=d.digest(d.canonical(z['receipt']));z['commit_receipt']['preview_receipt_sha256']=z['receipt_sha256'];z['commit_receipt_sha256']=d.digest(d.canonical(z['commit_receipt']))
        origin=deepcopy(w.origin());origin['first_commit_receipt']=z['commit_receipt'];raw=s.archive(s.seal(z),None,origin=origin)
        with self.assertRaisesRegex(ValueError,'Fixed mapping origin mismatch'):s.parse(raw)
    def test_recovery_legacy_fork_hold_and_retention_review(self):
        for name,p in [('bars',self.bars),('studio',self.studio)]:
            w=self.work(name,p);x,_=commit(w,self.v,p);raw=self.raw(name);h=d.digest(raw);dest=self.folder(name+'-restore')
            r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=x['receipt']['work_id'],expected_revision=1,source_retired=True)
            self.assertEqual(DurableWork.open(dest).current(),x);self.assertEqual((dest/'live.json').read_bytes(),raw)
            self.assertEqual(r.inspect(raw,expected_sha256=h)['e1_binding_sha256'],d.digest(d.canonical(bound(x))))
            for f in (r.e1_fork_plan,r.e2a_fork_plan):
                with self.assertRaises(ValueError):f(raw,expected_sha256=h,revision=1,expected_latest_revision=1)
            with self.assertRaises(ValueError):r.genesis_fork_plan(raw,expected_sha256=h,revision=1)
            backups=self.folder(name+'-backups');r.export_file(raw,backups/'a.json',expected_sha256=h);plan=q.plan(backups,[{'name':'a.json','sha256':h,'pinned':True}])['body'];self.assertEqual(plan['status'],'REVIEW');self.assertEqual((backups/'a.json').read_bytes(),raw)
    def test_invalid_source_and_unit(self):
        w=self.work('bars',self.bars);v=deepcopy(self.v);v['metrics'][0]['unit']='events'
        with self.assertRaises(ValueError):stage(w,v,self.bars)
        v=deepcopy(self.v);v['source'].update(type='chronicle-snapshot',receipt='a'*64,selection='all-exported');v['metrics'][0]['quality']='OBSERVED_EXPORT_COUNT';v['metrics'][1]['quality']='OBSERVED_EXPORT_COUNT';v['metrics'][2]['quality']='UNKNOWN_REAL_COUNT'
        with self.assertRaises(ValueError):stage(w,v,self.bars)
        self.assertEqual(self.render.call_count,0)
