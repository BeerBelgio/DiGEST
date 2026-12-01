"""Genesis Origin: actual Signal Bars, explicit injected errors, synthetic local files."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_origin as g
import digest_live as l
import digest_store as s
import digest_recovery as r
from digest_durable import DurableWork, ReconciliationRequired
from test_digest_live import B0,B50,prepare,rev,review,stage


def commit(w,data=B0):
    p,a=prepare(w,data);return w.confirm(**a),a


def first_fork(w):
    p=w.preview(**rev(w));a=review(w,p);return w.confirm(**a),a


def mutate(raw,fn):
    obj=d.contract.strict_load(raw);fn(obj['body']);obj['sha256']=g.sha(obj['body']);return d.canonical(obj)


class Genesis(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name)
        self.src=self.folder('source');self.w=DurableWork.create_genesis(self.src)
        self.c1,self.a1=commit(self.w);self.c2,self.a2=commit(self.w,B50)
        self.raw=(self.src/'live.json').read_bytes();self.h=d.digest(self.raw)
    def folder(self,name):
        p=self.root/name;p.mkdir();return p
    def fork(self,name='fork',revision=1):
        return DurableWork.create_fork(self.folder(name),self.raw,expected_sha256=self.h,revision=revision)
    def test_root_review_binding_and_retry(self):
        self.assertIsNone(self.w.origin()['intent']['source']);self.assertEqual(self.w.origin()['first_commit_receipt'],self.c1['commit_receipt'])
        w=DurableWork.open(self.src);self.assertEqual(w.confirm(**self.a2),self.c2);self.assertEqual(w.origin(),self.w.origin());self.assertEqual((self.src/'live.json').read_bytes(),self.raw)
    def test_no_origin_persisted_before_confirm(self):
        p=self.folder('new');w=DurableWork.create_genesis(p);preview,a=prepare(w)
        self.assertIsNone(w.origin());self.assertFalse((p/'live.json').exists())
        self.assertEqual(preview['receipt']['origin_binding'],g.binding(w.origin_intent()))
        c=w.confirm(**a);self.assertEqual(c['revision'],1);o=w.origin();c['commit_receipt']['commit_id']='0'*32
        self.assertEqual(w.origin(),o);self.assertEqual(DurableWork.open(p).origin(),o)
    def test_fork_approved_exact_draft_source_unchanged(self):
        w=self.fork();intent=w.origin_intent();self.assertEqual(intent['source']['source_commit_id'],self.c1['commit_id'])
        self.assertEqual(intent['source']['source_commit_receipt_sha256'],self.c1['commit_receipt_sha256'])
        self.assertEqual(intent['source']['source_session_sha256'],d.digest(self.c1['session']))
        with self.assertRaises(l.Conflict):stage(w,B50)
        c,a=first_fork(w);self.assertIsNone(c['parent_commit_id']);self.assertEqual(c['svg'],self.c1['svg']);self.assertNotEqual(c['receipt']['work_id'],self.w.status()['work_id']);self.assertEqual(w.confirm(**a),c)
        self.assertEqual((self.src/'live.json').read_bytes(),self.raw)
    def test_retention_and_detached_origin(self):
        w=self.fork();first_fork(w);origin=w.origin();copy=w.origin();copy['intent']['source']=None
        commit(w,B50);commit(w);p=self.root/'fork';x=DurableWork.open(p);record=s.Store(p).read()
        self.assertEqual(record['previous']['revision'],2);self.assertEqual(record['current']['revision'],3);self.assertEqual(x.origin(),origin)
        self.assertEqual(record['current']['receipt']['origin_binding']['first_commit_receipt_sha256'],g.sha(origin['first_commit_receipt']))
    def test_restore_and_nested_fork_without_original(self):
        w=self.fork();first_fork(w);commit(w,B50);commit(w);origin=w.origin();p=self.root/'fork';h=w.status()['archive_sha256'];cap=r.capture(p,expected_archive_sha256=h)
        backup=self.root/'backup.json';receipt=r.export_file(cap['archive'],backup,expected_sha256=h);self.assertEqual(receipt['origin_sha256'],g.sha(origin))
        raw=r.read_backup(backup,expected_sha256=h);(self.src/'live.json').unlink();(p/'live.json').unlink()
        dest=self.folder('restore');r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=w.status()['work_id'],expected_revision=3,source_retired=True)
        a=DurableWork.open(dest);self.assertEqual(a.origin(),origin);commit(a,B50);self.assertEqual(a.origin(),origin)
        child=DurableWork.create_fork(self.folder('child'),raw,expected_sha256=h,revision=3);first_fork(child)
        self.assertEqual(child.origin()['intent']['source']['source_origin_sha256'],g.sha(origin));self.assertEqual(child.origin()['intent']['source']['source_work_id'],w.status()['work_id'])
    def test_independent_branches(self):
        a,b=self.fork('a'),self.fork('b');first_fork(a);first_fork(b);oa,ob=a.origin(),b.origin();self.assertNotEqual(oa,ob);self.assertEqual(oa['intent']['source'],ob['intent']['source']);commit(a,B50);commit(b);self.assertNotEqual(a.current()['svg'],b.current()['svg']);self.assertEqual((a.origin(),b.origin()),(oa,ob))
    def test_tamper_origin_resealed_outer(self):
        w=self.fork();first_fork(w);commit(w,B50);commit(w);raw=(self.root/'fork'/'live.json').read_bytes()
        for fn in (lambda b:b['origin']['intent']['source'].__setitem__('source_archive_sha256','0'*64),lambda b:b['origin']['first_commit_receipt'].__setitem__('commit_id','0'*32),lambda b:b['origin']['intent'].__setitem__('work_id','0'*32),lambda b:b.pop('origin'),lambda b:(b.pop('origin'),b.update(schema=s.SCHEMA))):
            with self.subTest(fn=fn),self.assertRaises(ValueError):s.parse(mutate(raw,fn))
    def test_legacy_preserved_and_fork_unknown_ancestry(self):
        p=self.folder('old');w=DurableWork.create(p);c,a=commit(w);raw=(p/'live.json').read_bytes();x=DurableWork.open(p);self.assertIsNone(x.origin());self.assertEqual(x.confirm(**a),c);self.assertEqual((p/'live.json').read_bytes(),raw);commit(x,B50);self.assertIsNone(s.parse_envelope((p/'live.json').read_bytes())[2])
        f=DurableWork.create_fork(self.folder('derived'),raw,expected_sha256=d.digest(raw),revision=1);first_fork(f);self.assertIsNone(f.origin()['intent']['source']['source_origin_sha256']);self.assertEqual(f.origin()['intent']['source']['source_work_id'],w.status()['work_id'])
    def test_wrong_hash_or_missing_revision_no_destination_write(self):
        p=self.folder('bad');
        for h,n in [('0'*64,1),(self.h,3),(self.h,True)]:
            with self.assertRaises(ValueError):DurableWork.create_fork(p,self.raw,expected_sha256=h,revision=n)
            self.assertEqual(list(p.iterdir()),[])
    def test_origin_mutation_store_refused(self):
        c,_=commit(self.w);before=(self.src/'live.json').read_bytes()
        i=self.w.origin_intent();i['source']=self.fork().origin_intent()['source']
        with self.assertRaises(ValueError):s.Store(self.src).save(c,expected_archive_sha256=d.digest(before),origin_intent=i)
        self.assertEqual((self.src/'live.json').read_bytes(),before)
    def test_uncertain_first_commit(self):
        w=self.fork();p=w.preview(**rev(w));a=review(w,p)
        with patch.object(s.Store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):w.confirm(**a)
        self.assertIsNone(w.origin());self.assertTrue(w.status()['reconciliation_required']);self.assertEqual(w.reconcile()['outcome'],'CONFIRMED');self.assertEqual(w.origin(),DurableWork.open(self.root/'fork').origin());self.assertEqual(w.confirm(**a),w.current())
    def test_before_replace_failure(self):
        w=self.fork();p=w.preview(**rev(w));a=review(w,p)
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):w.confirm(**a)
        self.assertEqual(w.reconcile()['outcome'],'NOT_COMMITTED');self.assertIsNone(w.origin());self.assertFalse((self.root/'fork'/'live.json').exists());stage(w,B0);first_fork(w)
    def test_cas_competing_continuations(self):
        a=DurableWork.open(self.src);b=DurableWork.open(self.src);_,aa=prepare(a,B0);_,bb=prepare(b,B50);bar=Barrier(2)
        def run(x,args):
            bar.wait()
            try:x.confirm(**args);return 'win'
            except s.Conflict:return 'conflict'
        with ThreadPoolExecutor(2) as ex: f=ex.submit(run,a,aa);h=ex.submit(run,b,bb);self.assertCountEqual([f.result(),h.result()],['win','conflict'])
        x=DurableWork.open(self.src);self.assertEqual(x.origin(),self.w.origin());self.assertEqual(x.current()['revision'],3)
    def test_concurrent_first_writers(self):
        p=self.folder('race');gate=Barrier(2);read=s.Store.read
        # Force both public create calls past their empty-directory guard.
        def gated(store):
            gate.wait(timeout=10);return read(store)
        with patch.object(s.Store,'read',gated),ThreadPoolExecutor(2) as ex:
            f=ex.submit(DurableWork.create_genesis,p);h=ex.submit(DurableWork.create_genesis,p);a,b=f.result(),h.result()
        _,aa=prepare(a);_,bb=prepare(b,B50);bar=Barrier(2)
        def run(w,args):
            bar.wait()
            try:w.confirm(**args);return 'win'
            except s.Conflict:return 'conflict'
        with ThreadPoolExecutor(2) as ex: f=ex.submit(run,a,aa);h=ex.submit(run,b,bb);self.assertCountEqual([f.result(),h.result()],['win','conflict'])
        x=DurableWork.open(p);self.assertEqual(x.origin()['intent']['work_id'],x.status()['work_id'])
    def test_no_detached_salvage_for_origin(self):
        with self.assertRaises(ValueError):s.Store(self.src).inspect_previous()
    def test_unrelated_destination_refused(self):
        p=self.folder('occupied');(p/'keep').write_bytes(b'keep')
        with self.assertRaises(l.Conflict):DurableWork.create_fork(p,self.raw,expected_sha256=self.h,revision=1)
        self.assertEqual((p/'keep').read_bytes(),b'keep')
