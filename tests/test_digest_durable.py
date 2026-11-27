"""D3b coordinator tests; actual Signal Bars, explicit storage faults."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l
import digest_store as s
from digest_durable import DurableWork, ReconciliationRequired
from test_digest_live import B0, B50, S0, prepare, stage, rev, review


class Durable(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.path=Path(td.name)/'work';self.path.mkdir()
        self.w=DurableWork.create(self.path)
        self.store=s.Store(self.path)

    def commit(self, data=B0):
        p,a=prepare(self.w,data)
        return self.w.confirm(**a),a

    def child(self,code,*args):
        return subprocess.run([sys.executable,'-B','-c',code,str(self.path),*args],capture_output=True,text=True,timeout=20)

    def test_01_review_not_persistent(self):
        prepare(self.w);self.assertIsNone(self.w.current());self.assertIsNone(self.store.read())

    def test_02_save_before_ack_no_rerender(self):
        p,a=prepare(self.w);save=self.w._store.save
        def observe(snapshot,**kw):
            self.assertIsNone(self.w.current());self.assertEqual(snapshot['svg'],p['svg'])
            out=save(snapshot,**kw)
            self.assertEqual(self.store.read()['current'],snapshot);self.assertIsNone(self.w.current())
            return out
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')),patch.object(self.w._store,'save',side_effect=observe):
            c=self.w.confirm(**a)
        self.assertEqual(c,self.w.current());self.assertEqual(c,self.store.read()['current'])

    def test_03_latest_retry(self):
        c,a=self.commit();raw=self.store.path.read_bytes()
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            self.assertEqual(self.w.confirm(**a),c)
        self.assertEqual(raw,self.store.path.read_bytes())

    def test_04_reopen_exact_identity(self):
        c,a=self.commit();before=self.w.status()
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            w=DurableWork.open(self.path);self.assertEqual(w.current(),c);self.assertEqual(w.confirm(**a),c)
        self.assertEqual(w.status(),before)

    def test_05_reopen_new_revision(self):
        c,_=self.commit();self.w=DurableWork.open(self.path);b,_=self.commit(B50)
        self.assertEqual(b['revision'],2);self.assertEqual(b['parent_commit_id'],c['commit_id'])
        self.assertEqual(self.store.read()['previous'],c)

    def test_06_discard_uncommitted_preview_on_restart(self):
        c,_=self.commit();p,a=prepare(self.w,B50);w=DurableWork.open(self.path)
        self.assertEqual(w.current(),c);self.assertFalse(w.status()['has_draft'])
        with self.assertRaises(l.Conflict):w.confirm(**a)
        p2,a2=prepare(w,B50);self.assertNotEqual(p['preview_id'],p2['preview_id']);self.assertEqual(w.confirm(**a2)['revision'],2)

    def test_07_explicit_open_missing(self):
        with self.assertRaises(l.Conflict):DurableWork.open(self.path)
        with self.assertRaises(l.Conflict):DurableWork.create(self.path)
        self.assertIsNone(self.store.read())

    def test_08_create_existing_refused(self):
        c,_=self.commit();raw=self.store.path.read_bytes()
        with self.assertRaises(l.Conflict):DurableWork.create(self.path)
        self.assertEqual(raw,self.store.path.read_bytes())

    def test_09_invalid_approval_no_write_or_block(self):
        _,a=prepare(self.w)
        with self.assertRaises(l.Conflict):self.w.confirm(**{**a,'approval_id':'bad'})
        self.assertFalse(self.w.status()['reconciliation_required']);self.assertIsNone(self.store.read())
        self.assertEqual(self.w.confirm(**a)['revision'],1)

    def test_10_pre_replace_failure_and_reconcile(self):
        c,_=self.commit();_,a=prepare(self.w,B50);raw=self.store.path.read_bytes()
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.w.confirm(**a)
        self.assertEqual(c,self.w.current());self.assertEqual(raw,self.store.path.read_bytes())
        self.assertTrue(self.w.status()['reconciliation_required'])
        for action in (lambda:stage(self.w,B50),lambda:self.w.preview(**rev(self.w)),lambda:self.w.review(preview_id=a['preview_id'],receipt_sha256=a['receipt_sha256'],**rev(self.w)),lambda:self.w.confirm(**a)):
            with self.assertRaises(ReconciliationRequired):action()
        self.assertEqual(self.w.reconcile()['outcome'],'NOT_COMMITTED');self.assertFalse(self.w.status()['has_draft'])
        with self.assertRaises(l.Conflict):self.w.confirm(**a)
        self.assertEqual(self.commit(B50)[0]['revision'],2)

    def test_11_genesis_failure_reconcile(self):
        _,a=prepare(self.w)
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.w.confirm(**a)
        self.assertIsNone(self.w.current());self.assertEqual(self.w.reconcile()['outcome'],'NOT_COMMITTED')
        self.assertEqual(self.commit()[0]['revision'],1)

    def test_12_uncertain_save_reconcile_exact_proposal(self):
        c,_=self.commit();_,a=prepare(self.w,B50)
        with patch.object(self.w._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):self.w.confirm(**a)
            self.assertEqual(self.w.current(),c)
            self.assertTrue(self.w.status()['reconciliation_required'])
            with self.assertRaises(s.UncertainCommit):self.w.reconcile()
        disk=self.store.read()['current'];self.assertNotEqual(c,disk)
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            self.assertEqual(self.w.reconcile()['current'],disk);self.assertEqual(self.w.confirm(**a),disk)
        self.assertEqual(self.w.current(),disk)

    def test_13_wrong_ack_blocks_then_reconciles(self):
        _,a=prepare(self.w);save=self.w._store.save
        def bad(*args,**kwargs):
            save(*args,**kwargs);return {'archive_sha256':'wrong','changed':True}
        with patch.object(self.w._store,'save',side_effect=bad):
            with self.assertRaises(ReconciliationRequired):self.w.confirm(**a)
        self.assertIsNone(self.w.current());self.assertEqual(self.w.reconcile()['current'],self.store.read()['current'])

    def test_14_competing_work_no_auto_adoption(self):
        c,_=self.commit();other=DurableWork.open(self.path)
        _,a=prepare(self.w,B50);_,b=prepare(other,B0);winner=other.confirm(**b)
        with self.assertRaises(s.Conflict):self.w.confirm(**a)
        self.assertEqual(self.w.current(),c);self.assertEqual(self.store.read()['current'],winner)
        with self.assertRaises(ReconciliationRequired):self.w.reconcile()
        self.assertEqual(DurableWork.open(self.path).current(),winner)

    def test_15_stale_latest_retry_no_ack(self):
        c,a=self.commit();other=DurableWork.open(self.path);_,b=prepare(other,B50);other.confirm(**b)
        with self.assertRaises(s.Conflict):self.w.confirm(**a)
        self.assertEqual(self.w.current(),c);self.assertTrue(self.w.status()['reconciliation_required'])

    def test_16_missing_non_genesis_not_recreated(self):
        c,_=self.commit();_,a=prepare(self.w,B50);self.store.path.unlink()
        with self.assertRaises(s.Conflict):self.w.confirm(**a)
        with self.assertRaises(ReconciliationRequired):self.w.reconcile()
        self.assertIsNone(self.store.read());self.assertEqual(self.w.current(),c)

    def test_17_corrupt_archive_not_replaced(self):
        c,_=self.commit();_,a=prepare(self.w,B50);self.store.path.write_bytes(b'{broken')
        with self.assertRaises(ValueError):self.w.confirm(**a)
        with self.assertRaises(ValueError):self.w.reconcile()
        with self.assertRaises(ValueError):DurableWork.open(self.path)
        self.assertEqual(self.store.path.read_bytes(),b'{broken');self.assertEqual(self.w.current(),c)

    def test_18_reopen_process_idempotence(self):
        c,a=self.commit();r=self.child('''import sys,json
from digest_durable import DurableWork
w=DurableWork.open(sys.argv[1]);c=w.confirm(**json.loads(sys.argv[2]));print(json.dumps([c['commit_id'],w.status()]))''',json.dumps(a))
        self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout),[c['commit_id'],self.w.status()])

    def test_19_crash_after_replace_before_ack(self):
        c,_=self.commit();data=self.path.parent/'b.json';data.write_bytes(B50)
        receipt=self.path.parent/'approval.json'
        r=self.child('''import sys,os,signal,json
from pathlib import Path
from digest_durable import DurableWork
from test_digest_live import prepare
w=DurableWork.open(sys.argv[1]);_,a=prepare(w,Path(sys.argv[2]).read_bytes());Path(sys.argv[3]).write_text(json.dumps(a));w._store._sync_directory=lambda:os.kill(os.getpid(),signal.SIGKILL);w.confirm(**a)''',str(data),str(receipt))
        self.assertEqual(r.returncode,-9,r.stderr);a=json.loads(receipt.read_text())
        w=DurableWork.open(self.path);new=w.current();self.assertEqual(new['parent_commit_id'],c['commit_id']);self.assertEqual(new['revision'],2)
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):self.assertEqual(w.confirm(**a),new)

    def test_20_crash_before_replace(self):
        c,_=self.commit();data=self.path.parent/'b.json';data.write_bytes(B50)
        r=self.child('''import sys,os,signal
from pathlib import Path
import digest_store as s
from digest_durable import DurableWork
from test_digest_live import prepare
w=DurableWork.open(sys.argv[1]);_,a=prepare(w,Path(sys.argv[2]).read_bytes());s.os.replace=lambda *args:os.kill(os.getpid(),signal.SIGKILL);w.confirm(**a)''',str(data))
        self.assertEqual(r.returncode,-9,r.stderr);self.assertEqual(DurableWork.open(self.path).current(),c)
        self.assertEqual(len(list(self.path.glob('.digest-save-*'))),1)

    def test_21_two_real_competing_processes(self):
        c,_=self.commit();root=self.path.parent
        data=root/'b.json';data.write_bytes(B50)
        code='''import sys,time
from pathlib import Path
import digest_store as s
from digest_durable import DurableWork
from test_digest_live import prepare
w=DurableWork.open(sys.argv[1]);_,a=prepare(w,Path(sys.argv[2]).read_bytes());ready=Path(sys.argv[3]);ready.touch();go=Path(sys.argv[4]);deadline=time.monotonic()+10
while not go.exists():
 if time.monotonic()>deadline:raise RuntimeError('barrier timeout')
 time.sleep(.01)
try:print(w.confirm(**a)['commit_id'])
except s.Conflict:print('CONFLICT')'''
        import time
        ready=[root/'r1',root/'r2'];go=root/'go';ps=[]
        try:
            ps=[subprocess.Popen([sys.executable,'-B','-c',code,str(self.path),str(data),str(r),str(go)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for r in ready]
            deadline=time.monotonic()+10
            while not all(r.exists() for r in ready):
                if time.monotonic()>deadline or any(p.poll() is not None for p in ps):self.fail('barrier failed')
                time.sleep(.01)
            go.touch();outs=[]
            for p in ps:
                out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,0,err);outs.append(out.strip())
            self.assertCountEqual(outs,['CONFLICT',self.store.read()['current']['commit_id']]);self.assertEqual(self.store.read()['previous'],c)
        finally:
            for p in ps:
                if p.poll() is None:p.kill();p.communicate()

    def test_22_returned_snapshot_detached(self):
        c,_=self.commit();c['commit_receipt']['revision']=99
        self.assertEqual(self.w.current()['revision'],1);self.assertEqual(self.w.current(),self.store.read()['current'])

    def test_23_failed_new_render_preserves_disk(self):
        c,_=self.commit();stage(self.w,B50)
        with patch.object(d,'preview',side_effect=ValueError('injected')):
            with self.assertRaises(ValueError):self.w.preview(**rev(self.w))
        self.assertEqual(self.w.current(),c);self.assertEqual(self.store.read()['current'],c)

    def test_24_independent_works(self):
        c,_=self.commit();p=self.path.parent/'other';p.mkdir();w=DurableWork.create(p);_,a=prepare(w,B50);other=w.confirm(**a)
        self.assertNotEqual(other['receipt']['work_id'],c['receipt']['work_id']);self.assertEqual(self.w.current(),c)

    def test_25_no_stateful_fake_render(self):
        stage(self.w,S0)
        # Explicit preflight failure injection: NOT a stateful render test.
        with patch.object(d,'verify_runtime',side_effect=ValueError('missing runtime')):
            with self.assertRaises(ValueError):self.w.preview(**rev(self.w))
        self.assertIsNone(self.w.current());self.assertIsNone(self.store.read())

    def test_26_reconcile_without_pending_rejected(self):
        with self.assertRaises(l.Conflict):self.w.reconcile()

if __name__=='__main__':unittest.main(verbosity=2)
