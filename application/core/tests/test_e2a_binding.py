"""Offline E2a-C1 contract tests. Explicit transport double, never a renderer oracle."""
from copy import deepcopy
from pathlib import Path
import math
import tempfile
import unittest
from unittest.mock import patch
import chronicle_adapter as c
import digest_session as d
import digest_stateful_binding as b
import digest_store as s
import digest_recovery as r
import digest_retention as q
from digest_durable import DurableWork, ReconciliationRequired
from test_digest_live import B0, rev, review
from digest_ingress import metric


def stage(w, level, *, correction=False, instance='manual-e2a'):
    return w.stage_e2a(level=level, source_instance=instance, interpret_correction=correction, **rev(w))


def transport_double(data, *, expected_sha256):
    # Deliberately NOT artwork. Test only boundary handling and validation.
    plan=d.plan(data,expected_sha256=expected_sha256)
    doc=d.load(data,expected_sha256=expected_sha256)
    state=deepcopy(plan['previous'])
    _,_,evidence,phases,_=d.contract.validate(plan['input'])
    for key,row in state['projects'].items():
        n=max(row['evidence_peak'],evidence[key]['observed'])
        row.update(phase=phases[key],evidence_peak=n,cycle_peak=max(row['cycle_peak'],evidence[key]['cycles']),maturity=max(row['maturity'],d.PHASE_MATURITY[phases[key]]),biomass=round(1-math.exp(-n/14),6))
    svg=b'<svg xmlns="http://www.w3.org/2000/svg"><desc>TRANSPORT TEST DOUBLE - NOT ARTWORK</desc></svg>'
    receipt={**plan['receipt'],'schema':'digest-lab-preview/0.1','mapping_session_sha256':d.digest(d.canonical(doc['mapping_session'])),'svg_sha256':d.digest(svg),'state_sha256':d.digest(d.canonical(state))}
    return {'svg':svg,'state':state,'receipt':receipt}


REAL_PREVIEW = d.preview

def binding(x):return x['receipt']['e1_binding']
def peak(x):return x['state']['projects']['lab-nucleus-00']['evidence_peak']

class Contracts(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.path=self.folder('work');self.w=DurableWork.create_e1(self.path)
        mock=patch.object(d,'preview',side_effect=transport_double);self.render=mock.start();self.addCleanup(mock.stop)
    def folder(self,n):p=self.root/n;p.mkdir();return p
    def raw(self):return (self.path/'live.json').read_bytes()
    def propose(self,level,correction=False,w=None):
        w=self.w if w is None else w;stage(w,level,correction=correction);p=w.preview(**rev(w));return p,review(w,p)
    def commit(self,level,correction=False,w=None):
        w=self.w if w is None else w;p,a=self.propose(level,correction,w);n=self.render.call_count;x=w.confirm(**a);self.assertEqual(w.confirm(**a),x);self.assertEqual(self.render.call_count,n);return x,a
    def test_exact_binding_atomic_no_rerender(self):
        p,a=self.propose(22);self.assertIsNone(self.w.current());self.assertFalse((self.path/'live.json').exists())
        x=self.w.confirm(**a);self.assertEqual(self.render.call_count,1);self.assertEqual(x['state'],p['state']);self.assertEqual(x['svg'],p['svg']);self.assertEqual(binding(x),binding(p));self.assertEqual(s.parse(self.raw())[0],x)
        self.assertEqual(binding(x)['schema'],b.SCHEMA);self.assertEqual(binding(x)['interpretation'],'INITIAL');self.assertIsNone(binding(x)['watermark']);self.assertEqual(peak(x),22)
        self.assertEqual(self.w.confirm(**a),x);self.assertEqual(self.render.call_count,1)
    def test_reopen_and_correction(self):
        x,a=self.commit(22);raw=self.raw();self.w=DurableWork.open(self.path);self.assertEqual(self.w.confirm(**a),x);self.assertEqual(self.raw(),raw)
        for value in (None,22,5):
            with self.assertRaises(ValueError):stage(self.w,value)
        self.assertEqual(self.render.call_count,1);self.assertEqual(self.raw(),raw)
        y,_=self.commit(5,True);self.assertEqual(peak(y),22);self.assertEqual(y['input']['nuclei'][0]['observed'],5);self.assertEqual(binding(y)['interpretation'],'EXPLICIT_CORRECTION')
        z,_=self.commit(30);self.assertEqual(peak(z),30);self.assertEqual(s.parse(self.raw())[1],y)
    def test_source_and_mode_guards(self):
        self.commit(5);raw=self.raw()
        for val in (True,-1,10**9+1,1.5):
            with self.assertRaises(ValueError):stage(self.w,val)
        with self.assertRaises(ValueError):stage(self.w,6,instance='other')
        with self.assertRaises(ValueError):stage(self.w,6,correction=True)
        with self.assertRaises(ValueError):self.w.stage_e1(source_instance='manual-e2a',manual_rows=[metric('activity','Synthetic level','units',6,'MANUAL_SYNTHETIC')],**rev(self.w))
        with self.assertRaises(ValueError):self.w.stage(B0,expected_sha256=d.digest(B0),**rev(self.w))
        with self.assertRaises(ValueError):stage(DurableWork.create_genesis(self.folder('legacy')),1)
        other=DurableWork.create_e1(self.folder('bars'));other.stage_e1(source_instance='manual-e2a',manual_rows=[metric('a','A','u',1,'MANUAL_SYNTHETIC')],**rev(other))
        with patch.object(d,'preview',wraps=REAL_PREVIEW):
            p=other.preview(**rev(other));other.confirm(**review(other,p))
        with self.assertRaises(ValueError):stage(other,5)
        self.assertEqual(self.raw(),raw)
    def test_bad_approval_and_abandoned_draft(self):
        old,_=self.commit(22);raw=self.raw();p,a=self.propose(5,True)
        with self.assertRaises(ValueError):self.w.confirm(**(a|{'receipt_sha256':'0'*64}))
        stage(self.w,30)
        with self.assertRaises(ValueError):self.w.confirm(**a)
        self.assertEqual(self.raw(),raw);self.assertEqual(self.w.current(),old)
    def test_pre_replace(self):
        old,_=self.commit(22);raw=self.raw();_,a=self.propose(5,True)
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.w.confirm(**a)
        self.assertEqual(self.raw(),raw);self.assertEqual(self.w.current(),old);self.assertEqual(self.w.reconcile()['outcome'],'NOT_COMMITTED');self.assertEqual(self.render.call_count,2)
    def test_post_replace(self):
        old,_=self.commit(22);p,a=self.propose(5,True)
        with patch.object(self.w._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):self.w.confirm(**a)
        self.assertEqual(self.w.current(),old);x=s.parse(self.raw())[0];self.assertEqual(binding(x),binding(p));self.assertEqual(peak(x),22);self.assertEqual(self.w.reconcile()['current'],x);self.assertEqual(self.w.confirm(**a),x);self.assertEqual(self.render.call_count,2)
    def test_cas_competing(self):
        old,_=self.commit(22);other=DurableWork.open(self.path);_,a=self.propose(5,True,other);new,_=self.commit(30);raw=self.raw()
        with self.assertRaises(s.Conflict):other.confirm(**a)
        self.assertEqual(other.current(),old)
        with self.assertRaises(ReconciliationRequired):other.reconcile()
        self.assertEqual(s.parse(raw)[0],new);self.assertEqual(self.raw(),raw)
    def test_recovery_and_fork_retention_hold(self):
        self.commit(22);x,_=self.commit(5,True);raw=self.raw();h=d.digest(raw);dest=self.folder('restore')
        r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=x['receipt']['work_id'],expected_revision=2,source_retired=True)
        self.assertEqual(DurableWork.open(dest).current(),x);self.assertEqual((dest/'live.json').read_bytes(),raw)
        self.assertEqual(r.inspect(raw,expected_sha256=h)['e1_binding_sha256'],d.digest(d.canonical(binding(x))))
        with self.assertRaises(ValueError):r.e1_fork_plan(raw,expected_sha256=h,revision=1,expected_latest_revision=2)
        with self.assertRaises(ValueError):r.genesis_fork_plan(raw,expected_sha256=h,revision=1)
        backups=self.folder('backups');r.export_file(raw,backups/'a.json',expected_sha256=h);plan=q.plan(backups,[{'name':'a.json','sha256':h,'pinned':True}])['body'];self.assertEqual(plan['status'],'REVIEW');self.assertEqual(plan['issues'],[]);self.assertEqual((backups/'a.json').read_bytes(),raw);self.assertEqual(self.render.call_count,2)
    def test_binding_tamper_and_wrong_anchor(self):
        x,_=self.commit(22);p,a=self.propose(5,True);session=self.w._work._work.draft.session;rr=p['receipt']['d1_receipt'];state=p['state'];bound=binding(p)
        for key,value in [('interpretation','OBSERVED'),('watermark',{}),('evidence_sha256','0'*64),('publication_authorized',True),('schema','digest-e1-binding/0.1-experimental')]:
            with self.assertRaises(ValueError):b.validate(bound|{key:value},session,p['svg'],rr,state=state,base_revision=1)
        bad=deepcopy(state);row=bad['projects']['lab-nucleus-00'];row.update(evidence_peak=5,biomass=round(1-math.exp(-5/14),6));bad_rr=rr|{'state_sha256':d.digest(d.canonical(bad))}
        with self.assertRaisesRegex(ValueError,'State transition mismatch'):b.bind(c.canonical({k:bound[k] for k in ('dataset','watermark','interpretation')}),session,p['svg'],bad_rr,state=bad,base_revision=1)
        with self.assertRaises(ValueError):b.validate(bound,session,p['svg'],rr,state=state,base_revision=0)
    def test_genesis_exact_template_and_mismatched_projection(self):
        data,meta=b.prepare(None,source_instance='a',level=5);out=transport_double(data,expected_sha256=d.digest(data));doc=d.load(data,expected_sha256=d.digest(data));doc['mapping_session']['timeline']['rates']['activity']=1
        altered=d.build(doc['mapping_session'],doc['anchor']);result=transport_double(altered,expected_sha256=d.digest(altered))
        with self.assertRaisesRegex(ValueError,'Dataset/session mismatch'):b.bind(meta,altered,result['svg'],result['receipt'],state=result['state'],base_revision=0)
        with self.assertRaises(ValueError):b.bind(meta,data,out['svg']+b' ',out['receipt'],state=out['state'],base_revision=0)
        wrong=d.build(doc['mapping_session'],d.make_anchor(d.plan(data,expected_sha256=d.digest(data))['input'],out['state']));result=transport_double(wrong,expected_sha256=d.digest(wrong))
        with self.assertRaisesRegex(ValueError,'Pinned genesis anchor'):b.bind(meta,wrong,result['svg'],result['receipt'],state=result['state'],base_revision=0)
    def test_store_rejects_resealed_binding(self):
        self.commit(22);x,_=self.commit(5,True);bad=deepcopy(x);bad['receipt']['e1_binding']['interpretation']='OBSERVED'
        bad['receipt_sha256']=d.digest(d.canonical(bad['receipt']));bad['commit_receipt']['preview_receipt_sha256']=bad['receipt_sha256'];bad['commit_receipt_sha256']=d.digest(d.canonical(bad['commit_receipt']))
        with self.assertRaisesRegex(ValueError,'Invalid interpretation'):s.seal(bad)
        bad=deepcopy(x);bad['receipt']['e1_binding']['schema']='digest-e1-binding/0.1-experimental';bad['receipt_sha256']=d.digest(d.canonical(bad['receipt']));bad['commit_receipt']['preview_receipt_sha256']=bad['receipt_sha256'];bad['commit_receipt_sha256']=d.digest(d.canonical(bad['commit_receipt']))
        with self.assertRaises(ValueError):s.seal(bad)
    def test_real_render_missing_runtime_fails_closed(self):
        # Do not rely on font availability; explicitly fail the runtime preflight.
        stage(self.w,5)
        with patch.object(d,'preview',side_effect=ValueError('runtime unavailable')):
            with self.assertRaises(ValueError):self.w.preview(**rev(self.w))
        self.assertIsNone(self.w.current());self.assertFalse((self.path/'live.json').exists());self.assertFalse(self.w.status()['reviewed'])
