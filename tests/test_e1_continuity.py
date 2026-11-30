"""E1-C2 synthetic fork, exact recovery and cross-window continuity."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import digest_e1_binding as e
import digest_ingress as i
import digest_live as l
import digest_recovery as r
import digest_retention as q
import digest_session as d
import digest_store as s
from digest_durable import DurableWork
from test_digest_live import rev,review
import test_ingress as prior

class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):prior.E1.setUpClass();cls.f=prior.E1()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.parent=DurableWork.create_e1(self.folder('parent'))
    def folder(self,name):p=self.root/name;p.mkdir();return p
    def raw(self,w):return w._store.path.read_bytes()
    def binding(self,x):return x['receipt']['e1_binding']
    def stage(self,w,name='full',previous=None):
        b,m=self.f.inputs[name]
        return w.stage_e1(body=b,manifest=m,trusted_digest=self.f.receipts[name],source_instance='fixture-b4',previous_source=None if previous is None else self.f.inputs[previous],**rev(w))
    def confirm(self,w):
        p=w.preview(**rev(w));a=review(w,p)
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):x=w.confirm(**a);self.assertEqual(w.confirm(**a),x)
        return x,a
    def commit(self,w,name='full',previous=None):self.stage(w,name,previous);return self.confirm(w)[0]
    def fork(self,revision=1,latest=2):
        raw=self.raw(self.parent);return DurableWork.create_e1_fork(self.folder('fork'),raw,expected_sha256=d.digest(raw),revision=revision,expected_latest_revision=latest)
    def setup_fork(self):
        a=self.commit(self.parent);b=self.commit(self.parent,'pr-only','full');return a,b,self.fork()
    def backup(self,w,folder,name,pinned=False):
        raw=self.raw(w);h=d.digest(raw);r.export_file(raw,folder/name,expected_sha256=h);return dict(name=name,sha256=h,pinned=pinned)
    def restore(self,w,name):
        raw=self.raw(w);x=w.current();target=self.folder(name)
        r.restore_copy(raw,target,expected_sha256=d.digest(raw),expected_work_id=x['receipt']['work_id'],expected_revision=x['revision'],source_retired=True)
        return DurableWork.open(target)
    def test_historical_binding_and_floor_distinct(self):
        a,b,w=self.setup_fork();parent_raw=self.raw(self.parent);intent=w.origin_intent();f=intent['e1_fork']
        self.assertEqual(f['historical_binding_sha256'],d.digest(d.canonical(self.binding(a))));self.assertEqual(f['floor'],e.metadata(self.binding(b)))
        self.assertIsNone(w.current());self.assertFalse(w._store.path.exists())
        with self.assertRaises(l.Conflict):self.stage(w,'full','pr-only')
        x,_=self.confirm(w);self.assertEqual(x['session'],a['session']);self.assertEqual(x['svg'],a['svg']);self.assertEqual(self.binding(x),self.binding(a));self.assertNotEqual(x['receipt']['work_id'],a['receipt']['work_id']);self.assertEqual(self.raw(self.parent),parent_raw)
    def test_first_advance_uses_floor_after_reopen(self):
        a,b,w=self.setup_fork();x,_=self.confirm(w);w=DurableWork.open(w._store.directory);raw=self.raw(w)
        with self.assertRaises(ValueError):self.stage(w,'full','full') # prior historical bytes not floor bytes
        self.assertEqual(self.raw(w),raw);z=self.commit(w,'pr-only','pr-only');self.assertEqual(self.binding(z),self.binding(b));self.assertEqual(z['revision'],2)
        y=self.commit(w,'full','pr-only');self.assertEqual(self.binding(y)['watermark']['revision'],3);self.assertEqual(w.origin()['intent']['e1_fork']['floor'],e.metadata(self.binding(b)))
        self.assertEqual(s.parse(self.raw(w))[1],z)
    def test_exact_restore_and_receipt_after_history_ages_out(self):
        a,b,w=self.setup_fork();self.confirm(w);self.commit(w,'full','pr-only');self.commit(w,'full','full');raw=self.raw(w)
        with patch.object(d,'preview',side_effect=AssertionError('render on recovery')):
            receipt=r.inspect(raw,expected_sha256=d.digest(raw));restored=self.restore(w,'restore')
        self.assertEqual(receipt['schema'],'digest-checkpoint-receipt/0.3-experimental');self.assertEqual(receipt['e1_binding_sha256'],d.digest(d.canonical(self.binding(w.current()))));self.assertEqual(receipt['fork_continuity_sha256'],d.digest(d.canonical(w.origin()['intent']['e1_fork'])));self.assertEqual(self.raw(restored),raw);self.assertEqual(w.origin(),restored.origin())
    def test_bad_pin_missing_revision_nested_and_legacy_api_hold(self):
        a,b,w=self.setup_fork();raw=self.raw(self.parent);h=d.digest(raw)
        for kw in [dict(expected_sha256='0'*64,revision=1,expected_latest_revision=2),dict(expected_sha256=h,revision=0,expected_latest_revision=2),dict(expected_sha256=h,revision=1,expected_latest_revision=1)]:
            with self.assertRaises(ValueError):r.e1_fork_plan(raw,**kw)
        with self.assertRaises(r.RecoveryConflict):r.genesis_fork_plan(raw,expected_sha256=h,revision=1)
        self.confirm(w);raw=self.raw(w)
        with self.assertRaises(r.RecoveryConflict):r.e1_fork_plan(raw,expected_sha256=d.digest(raw),revision=1,expected_latest_revision=1)
    def test_failure_before_first_fork_save_leaves_no_archive(self):
        a,b,w=self.setup_fork();p=w.preview(**rev(w));approval=review(w,p)
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):w.confirm(**approval)
        self.assertIsNone(w.current());self.assertFalse(w._store.path.exists());self.assertEqual(w.reconcile()['outcome'],'NOT_COMMITTED');self.assertIsNone(w.origin())
    def test_uncertain_first_fork_save_reconciles_exactly(self):
        a,b,w=self.setup_fork();p=w.preview(**rev(w));approval=review(w,p)
        with patch.object(w._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):w.confirm(**approval)
        disk=s.parse(self.raw(w))[0];self.assertEqual(w.reconcile()['current'],disk);self.assertEqual(w.confirm(**approval),disk);self.assertEqual(self.binding(disk),self.binding(a));self.assertEqual(w.origin()['intent']['e1_fork']['floor'],e.metadata(self.binding(b)))
    def test_cross_window_regression_holds_even_same_origin(self):
        self.commit(self.parent);other=self.restore(self.parent,'parallel');folder=self.folder('backups');self.commit(self.parent,'pr-only','full');self.commit(self.parent,'full','pr-only');first=self.backup(self.parent,folder,'a.json',True)
        for _ in range(4):self.commit(other,'full','full')
        second=self.backup(other,folder,'b.json');before={x.name:x.read_bytes() for x in folder.iterdir()};body=q.plan(folder,[first,second])['body']
        self.assertEqual(body['status'],'HOLD');self.assertIn('OBSERVED_E1_CONTINUITY_CONFLICT',[x['reason'] for x in body['issues']]);self.assertTrue(all(x['decision']=='HOLD' for x in body['entries']));self.assertEqual(before,{x.name:x.read_bytes() for x in folder.iterdir()})
    def test_valid_disjoint_windows_and_returning_receipt(self):
        self.commit(self.parent);folder=self.folder('backups');first=self.backup(self.parent,folder,'a.json',True)
        self.commit(self.parent,'pr-only','full');self.commit(self.parent,'full','pr-only');self.commit(self.parent,'full','full');second=self.backup(self.parent,folder,'b.json');body=q.plan(folder,[first,second])['body'];self.assertEqual(body['status'],'REVIEW');self.assertEqual(body['schema'],'digest-retention-plan/0.3-experimental');self.assertEqual({x['decision'] for x in body['entries']},{'KEEP_PINNED','KEEP_RECENT'})
    def test_fork_retention_uses_effective_floor_and_no_false_hold(self):
        a,b,w=self.setup_fork();self.confirm(w);folder=self.folder('backups');first=self.backup(w,folder,'a.json',True);self.commit(w,'pr-only','pr-only');self.commit(w,'full','pr-only');self.commit(w,'full','full');second=self.backup(w,folder,'b.json');body=q.plan(folder,[first,second])['body'];self.assertEqual(body['status'],'REVIEW');row=next(x for x in body['entries'] if x['name']=='a.json');self.assertEqual(row['effective_watermark_sha256'],d.digest(d.canonical(self.binding(b)['watermark'])))
    def test_floor_tamper_rejected_even_resealed_outer_hash(self):
        a,b,w=self.setup_fork();self.confirm(w);obj=d.contract.strict_load(self.raw(w));obj['body']['origin']['intent']['e1_fork']['floor_commit_id']='0'*32;obj['sha256']=d.digest(d.canonical(obj['body']))
        with self.assertRaises(ValueError):s.parse(d.canonical(obj))
    def test_manual_fork_without_watermark(self):
        row=i.metric('a','Count','u',2,'MANUAL_SYNTHETIC');self.parent.stage_e1(source_instance='manual',manual_rows=[row],**rev(self.parent));a,_=self.confirm(self.parent);row2={**row,'value':5};self.parent.stage_e1(source_instance='manual',manual_rows=[row2],**rev(self.parent));b,_=self.confirm(self.parent);w=self.fork();x,_=self.confirm(w);self.assertEqual(self.binding(x),self.binding(a));self.assertIsNone(w.origin()['intent']['e1_fork']['floor']['watermark']);w.stage_e1(source_instance='manual',manual_rows=[row2],**rev(w));z,_=self.confirm(w);self.assertEqual(self.binding(z),self.binding(b))
    def test_fork_current_revision_has_same_floor(self):
        self.commit(self.parent);b=self.commit(self.parent,'pr-only','full');w=self.fork(2);x,_=self.confirm(w);self.assertEqual(self.binding(x),self.binding(b));self.assertEqual(w.origin()['intent']['e1_fork']['floor_revision'],2)
    def test_observed_gap_detects_namespace_scope_and_count_conflict(self):
        a=self.commit(self.parent);b=self.commit(self.parent,'pr-only','full');x=self.binding(a);y=self.binding(b)
        for mut in ('namespace','evict','count','revision'):
            z=copy.deepcopy(y)
            if mut=='namespace':z['watermark']['lineage']='0'*64
            elif mut=='evict':z['watermark']['scopes'].pop()
            elif mut=='count':z['watermark']['scopes'][0]['revision']+=1;z['watermark']['scopes'][0]['observation_count']=0
            else:z['watermark']['revision']+=5
            with self.subTest(mut=mut),self.assertRaises(ValueError):e.observed_follows(x,z,3)
