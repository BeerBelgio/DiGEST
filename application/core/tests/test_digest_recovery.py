"""D3c1 actual Signal Bars and isolated backup/recovery. No Studio37 rendering claim."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
from digest_durable import DurableWork
from test_digest_live import B0,B50,prepare

class Recovery(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.root=Path(td.name);self.src=self.root/'source';self.src.mkdir()
        self.dest=self.root/'recovery';self.dest.mkdir()
        self.w=DurableWork.create(self.src);self.c1,self.a1=self.commit(self.w,B0);self.c2,self.a2=self.commit(self.w,B50)
        self.h=self.w.status()['archive_sha256'];self.cp=r.capture(self.src,expected_archive_sha256=self.h);self.raw=self.cp['archive']
    def commit(self,w,data):
        _,a=prepare(w,data);return w.confirm(**a),a
    def restore(self,**kw):
        args={'expected_sha256':self.h,'expected_work_id':self.w.status()['work_id'],'expected_revision':2,'source_retired':True}
        args.update(kw);return r.restore_copy(self.raw,self.dest,**args)
    def test_exact_capture_and_receipt(self):
        self.assertEqual(self.raw,(self.src/'live.json').read_bytes());self.assertEqual(d.digest(self.raw),self.h)
        self.assertEqual(self.cp['receipt'],r.inspect(self.raw,expected_sha256=self.h));self.assertEqual(self.cp['receipt']['previous_revision'],1)
    def test_capture_stale(self):
        self.commit(self.w,B0)
        with self.assertRaises(ValueError):r.capture(self.src,expected_archive_sha256=self.h)
    def test_invalid_digest(self):
        with self.assertRaises(ValueError):r.inspect(self.raw,expected_sha256='0'*64)
    def test_truncated_even_rehashed(self):
        with self.assertRaises(ValueError):r.inspect(self.raw[:-1],expected_sha256=d.digest(self.raw[:-1]))
    def test_export_read(self):
        p=self.root/'backup.json';self.assertEqual(r.export_file(self.raw,p,expected_sha256=self.h),self.cp['receipt']);self.assertEqual(r.read_backup(p,expected_sha256=self.h),self.raw)
    def test_export_never_clobbers(self):
        p=self.root/'backup.json';p.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):r.export_file(self.raw,p,expected_sha256=self.h)
        self.assertEqual(p.read_bytes(),b'keep')
    def test_symlink_refused(self):
        p=self.root/'backup.json';q=self.root/'link.json';p.write_bytes(self.raw);q.symlink_to(p)
        with self.assertRaises(OSError):r.read_backup(q,expected_sha256=self.h)
        with self.assertRaises(FileExistsError):r.export_file(self.raw,q,expected_sha256=self.h)
        self.assertEqual(p.read_bytes(),self.raw)
    def test_live_filename_refused(self):
        with self.assertRaises(ValueError):r.export_file(self.raw,self.root/'live.json',expected_sha256=self.h)
    def test_export_concurrent(self):
        p=self.root/'backup.json'
        def run():
            try:r.export_file(self.raw,p,expected_sha256=self.h);return 'saved'
            except FileExistsError:return 'conflict'
        with ThreadPoolExecutor(2) as ex:results=list(ex.map(lambda _:run(),range(2)))
        self.assertCountEqual(results,['saved','conflict']);self.assertEqual(p.read_bytes(),self.raw)
    def test_restore_exact_no_render(self):
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            self.assertTrue(self.restore()['changed']);w=DurableWork.open(self.dest);self.assertEqual(w.current(),self.c2);self.assertEqual(w.confirm(**self.a2),self.c2)
        self.assertEqual((self.dest/'live.json').read_bytes(),self.raw)
    def test_restore_after_source_loss(self):
        (self.src/'live.json').unlink();self.restore();self.assertEqual(DurableWork.open(self.dest).current(),self.c2)
    def test_restore_confirmation(self):
        for kw in ({'source_retired':False},{'expected_revision':1},{'expected_work_id':'wrong'},{'expected_revision':True}):
            with self.assertRaises(r.RecoveryConflict):self.restore(**kw)
        self.assertEqual(list(self.dest.iterdir()),[])
    def test_restore_refuses_unrelated_files(self):
        p=self.dest/'keep';p.write_bytes(b'x')
        with self.assertRaises(r.RecoveryConflict):self.restore()
        self.assertEqual(p.read_bytes(),b'x');self.assertFalse((self.dest/'live.json').exists())
    def test_restore_refuses_corrupt_dest(self):
        p=self.dest/'live.json';p.write_bytes(b'corrupt')
        with self.assertRaises(r.RecoveryConflict):self.restore()
        self.assertEqual(p.read_bytes(),b'corrupt')
    def test_restore_idempotent(self):
        self.assertTrue(self.restore()['changed']);self.assertFalse(self.restore()['changed']);self.assertEqual((self.dest/'live.json').read_bytes(),self.raw)
    def test_restore_different_valid_dest_refused(self):
        w=DurableWork.create(self.dest);self.commit(w,B0);old=(self.dest/'live.json').read_bytes()
        with self.assertRaises(r.RecoveryConflict):self.restore()
        self.assertEqual((self.dest/'live.json').read_bytes(),old)
    def test_restore_pre_replace_error(self):
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.restore()
        self.assertFalse((self.dest/'live.json').exists());self.assertTrue(self.restore()['changed'])
    def test_restore_uncertain_then_retry(self):
        with patch.object(s.Store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):self.restore()
        self.assertEqual((self.dest/'live.json').read_bytes(),self.raw);self.assertFalse(self.restore()['changed'])
    def test_fork_previous_new_work(self):
        with patch.object(d,'preview',side_effect=AssertionError('planning must not render')):
            p=r.fork_plan(self.raw,expected_sha256=self.h,revision=1)
        self.assertEqual(p['draft'],B0);self.assertEqual(p['receipt']['source_commit_id'],self.c1['commit_id'])
        self.assertEqual(self.w.current(),self.c2);w=DurableWork.create(self.dest);c,_=self.commit(w,p['draft']);self.assertEqual(c['revision'],1);self.assertNotEqual(c['receipt']['work_id'],self.c2['receipt']['work_id']);self.assertEqual(c['svg'],self.c1['svg']);self.assertIsNone(c['parent_commit_id'])
    def test_fork_missing_revision(self):
        for n in (0,3,True):
            with self.assertRaises(ValueError):r.fork_plan(self.raw,expected_sha256=self.h,revision=n)
    def test_retention_and_stale_backup(self):
        c3,_=self.commit(self.w,B0);h3=self.w.status()['archive_sha256'];new=r.capture(self.src,expected_archive_sha256=h3)
        self.assertEqual(r.inspect(new['archive'],expected_sha256=h3)['previous_revision'],2)
        self.assertEqual(r.inspect(self.raw,expected_sha256=self.h)['revision'],2);self.assertEqual(c3['revision'],3)
    def test_export_uncertain_visible(self):
        p=self.root/'backup.json'
        with patch.object(r,'_sync',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):r.export_file(self.raw,p,expected_sha256=self.h)
        self.assertEqual(r.read_backup(p,expected_sha256=self.h),self.raw)
    def test_backup_budget(self):
        with patch.object(s,'MAX_FILE',len(self.raw)-1):
            with self.assertRaises(ValueError):r.inspect(self.raw,expected_sha256=self.h)
    def test_restore_continue(self):
        self.restore();w=DurableWork.open(self.dest);c,_=self.commit(w,B0);self.assertEqual(c['revision'],3);self.assertEqual(c['parent_commit_id'],self.c2['commit_id']);self.assertEqual(w.status()['work_id'],self.w.status()['work_id'])
