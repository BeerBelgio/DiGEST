"""E1-C1 local synthetic transaction spike; real Signal Bars, injected IO failures."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import chronicle_adapter as c
import digest_e1_binding as e
import digest_ingress as i
import digest_provenance as p
import digest_session as d
import digest_store as s
import digest_live as l
import digest_recovery as r
import digest_retention as q
from digest_durable import DurableWork, ReconciliationRequired
from test_digest_live import B0, rev, review
import test_ingress as prior

class Atomic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.E1.setUpClass();cls.f=prior.E1()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.path=self.root/'work';self.path.mkdir()
        self.w=DurableWork.create_e1(self.path)
    def stage(self,name='full',previous=None,work=None,**extra):
        w=self.w if work is None else work
        b,m=self.f.inputs[name]
        return w.stage_e1(body=b,manifest=m,trusted_digest=self.f.receipts[name],source_instance='fixture-b4',previous_source=None if previous is None else self.f.inputs[previous],**(rev(w)|extra))
    def prepare(self,name='full',previous=None,work=None):
        w=self.w if work is None else work;self.stage(name,previous,w)
        v=w.preview(**rev(w));return v,review(w,v)
    def commit(self,name='full',previous=None,work=None):
        w=self.w if work is None else work;v,a=self.prepare(name,previous,w)
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render during confirm')):
            out=w.confirm(**a);self.assertEqual(w.confirm(**a),out)
        self.assertEqual(out['receipt'],v['receipt']);self.assertEqual(out['svg'],v['svg']);return out,a
    def raw(self):return (self.path/'live.json').read_bytes()
    def binding(self,x):return x['receipt']['e1_binding']
    def test_one_render_preview_review_and_confirm_atomic(self):
        with patch.object(d,'preview',wraps=d.preview) as render:
            self.stage();self.assertEqual(render.call_count,0)
            v=self.w.preview(**rev(self.w));a=review(self.w,v);self.assertEqual(render.call_count,1)
            self.assertIsNone(self.w.current());self.assertIsNone(self.w.origin());self.assertFalse((self.path/'live.json').exists())
            out=self.w.confirm(**a);self.assertEqual(render.call_count,1)
        self.assertEqual(self.binding(v),self.binding(out));self.assertEqual(self.binding(out)['evidence_sha256'],c.sha(p.seal_chronicle(self.f.snap('full'))))
        self.assertEqual(c.decode(e.validate(self.binding(out),out['session'],out['svg'],out['receipt']['d1_receipt']))['dataset'],i.project(self.f.snap('full'))['dataset'])
        self.assertEqual(d.contract.strict_load(self.raw())['body']['schema'],s.E1_SCHEMA)
        self.assertEqual(set(x.name for x in self.path.iterdir()),{'live.json','live.lock'})
    def test_omission_reopen_and_return(self):
        a,_=self.commit();b,k=self.commit('pr-only','full');self.assertEqual(len(self.binding(b)['watermark']['scopes']),6)
        self.assertEqual(self.binding(b)['dataset']['metrics'][0]['value'],4)
        self.w=DurableWork.open(self.path);self.assertEqual(self.w.confirm(**k),b)
        z,_=self.commit('full','pr-only');self.assertEqual(z['revision'],3);self.assertEqual(self.binding(z)['watermark']['revision'],3)
        self.assertEqual(s.parse_envelope(self.raw())[1],b);self.assertEqual(self.w.origin()['first_commit_receipt'],a['commit_receipt'])
    def test_repeated_source_does_not_increment_watermark(self):
        a,_=self.commit();b,_=self.commit('full','full');self.assertEqual(self.binding(a),self.binding(b));self.assertEqual(b['revision'],2)
    def test_abandoned_proposal_no_watermark_advance(self):
        a,_=self.commit();raw=self.raw();self.prepare('pr-only','full');self.assertEqual(self.raw(),raw);self.assertEqual(self.w.current(),a)
        self.w=DurableWork.open(self.path);b,_=self.commit('full','full');self.assertEqual(self.binding(b)['watermark']['revision'],1)
    def test_bad_approval_and_stale_preview(self):
        v,a=self.prepare();self.prepare('pr-only')
        with self.assertRaises(l.Conflict):self.w.confirm(**a)
        self.assertFalse((self.path/'live.json').exists())
    def test_competing_cas_never_adopts_other_source(self):
        a,_=self.commit();other=DurableWork.open(self.path);_,stale=self.prepare('full','full',other)
        b,_=self.commit('pr-only','full');raw=self.raw()
        with self.assertRaises(s.Conflict):other.confirm(**stale)
        self.assertEqual(other.current(),a)
        with self.assertRaises(ReconciliationRequired):other.reconcile()
        self.assertEqual(self.raw(),raw);self.assertEqual(s.parse(raw)[0],b)
    def test_pre_replace_failure_preserves_both(self):
        a,_=self.commit();raw=self.raw();_,approval=self.prepare('pr-only','full')
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.w.confirm(**approval)
        self.assertEqual(self.raw(),raw);self.assertEqual(self.w.current(),a)
        self.assertEqual(self.w.reconcile()['outcome'],'NOT_COMMITTED');self.assertEqual(self.w.current(),a)
    def test_post_replace_uncertain_preserves_proposed_pair(self):
        a,_=self.commit();_,approval=self.prepare('pr-only','full')
        with patch.object(self.w._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):self.w.confirm(**approval)
        self.assertEqual(self.w.current(),a);disk=s.parse(self.raw())[0];self.assertEqual(self.binding(disk)['watermark']['revision'],2)
        self.assertEqual(self.w.reconcile()['current'],disk);self.assertEqual(self.w.confirm(**approval),disk)
    def test_external_source_required_for_next_stage(self):
        a,_=self.commit();self.w=DurableWork.open(self.path);raw=self.raw()
        for previous in (None,'local','pr-only'):
            with self.assertRaises(ValueError):self.stage('pr-only',previous)
        self.assertEqual(self.w.current(),a);self.assertEqual(self.raw(),raw)
    def test_manual_missing_and_zero(self):
        rows=[i.metric('a','Missing','u',None,'MANUAL_MISSING'),i.metric('b','Zero','u',0,'MANUAL_SYNTHETIC')]
        self.w.stage_e1(manual_rows=rows,source_instance='manual',**rev(self.w));v=self.w.preview(**rev(self.w));a=review(self.w,v);out=self.w.confirm(**a)
        self.assertIsNone(self.binding(out)['watermark']);self.assertEqual([x['value'] for x in self.binding(out)['dataset']['metrics']],[None,0])
        with self.assertRaises(ValueError):self.stage('full')
    def test_mode_switch_and_raw_stage_held(self):
        a,_=self.commit();raw=self.raw()
        with self.assertRaises(l.Conflict):self.w.stage(B0,expected_sha256=d.digest(B0),**rev(self.w))
        with self.assertRaises(ValueError):self.stage('local','full')
        self.assertEqual(self.raw(),raw);self.assertEqual(self.w.current(),a)
    def test_bad_binding_or_downgrade_rejected(self):
        a,_=self.commit();obj=d.contract.strict_load(self.raw())
        obj['body']['schema']=s.ORIGIN_SCHEMA;obj['sha256']=d.digest(d.canonical(obj['body']))
        with self.assertRaises(ValueError):s.parse(d.canonical(obj))
        x=copy.deepcopy(self.binding(a));x['watermark']['current_manifest_sha256']='0'*64
        with self.assertRaises(ValueError):e.validate(x,a['session'],a['svg'],a['receipt']['d1_receipt'])
        x=copy.deepcopy(self.binding(a));x['dataset']['metrics'][0]['value']+=1
        with self.assertRaises(ValueError):e.validate(x,a['session'],a['svg'],a['receipt']['d1_receipt'])
    def test_archive_recovery_no_rerender_and_fork_held(self):
        a,_=self.commit();b,k=self.commit('pr-only','full');raw=self.raw();h=d.digest(raw);dest=self.root/'dest';dest.mkdir()
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            cap=r.capture(self.path,expected_archive_sha256=h);self.assertEqual(cap['archive'],raw)
            r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=self.w.status()['work_id'],expected_revision=2,source_retired=True)
            w=DurableWork.open(dest);self.assertEqual(w.current(),b);self.assertEqual(w.confirm(**k),b)
            with self.assertRaises(r.RecoveryConflict):r.genesis_fork_plan(raw,expected_sha256=h,revision=1)
        self.assertEqual((dest/'live.json').read_bytes(),raw)
    def test_fresh_process_reopen_exact_retry(self):
        a,k=self.commit();code="""import json,sys
from digest_durable import DurableWork
from unittest.mock import patch
with patch('digest_session.preview',side_effect=AssertionError('unexpected render')):
 w=DurableWork.open(sys.argv[1]); x=w.confirm(**json.loads(sys.argv[2])); print(x['receipt']['e1_binding']['evidence_sha256'])
"""
        run=subprocess.run([sys.executable,'-B','-c',code,str(self.path),json.dumps(k)],text=True,capture_output=True,timeout=30)
        self.assertEqual(run.returncode,0,run.stderr);self.assertEqual(run.stdout.strip(),self.binding(a)['evidence_sha256'])
    def test_retention_reads_bound_archives(self):
        _,_=self.commit();folder=self.root/'backups';folder.mkdir();catalog=[]
        for idx,name,prior_name in [(1,None,None),(2,'pr-only','full'),(3,'full','pr-only')]:
            if name:self.commit(name,prior_name)
            raw=self.raw();h=d.digest(raw);n=f'b{idx}.json';r.export_file(raw,folder/n,expected_sha256=h);catalog.append({'name':n,'sha256':h,'pinned':idx==1})
        before={x.name:x.read_bytes() for x in folder.iterdir()};plan=q.plan(folder,catalog)['body'];self.assertEqual(plan['status'],'REVIEW');self.assertFalse(plan['deletion_authorized']);self.assertEqual({x.name:x.read_bytes() for x in folder.iterdir()},before)
        self.assertEqual({x['decision'] for x in plan['entries']},{'KEEP_PINNED','KEEP_RECENT'})
    def test_nonfixture_refused(self):
        doc,rows=self.f.docs();rows[0]['action']='UPDATED';b,m,h=self.f.pack(doc,rows)
        with self.assertRaises(ValueError):self.w.stage_e1(body=b,manifest=m,trusted_digest=h,source_instance='fixture-b4',**rev(self.w))
        self.assertIsNone(self.w.current());self.assertFalse((self.path/'live.json').exists())
