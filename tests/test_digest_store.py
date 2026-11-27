import copy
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

ROOT=Path(__file__).resolve().parents[1]
B0=(ROOT/'evidence/bars-t0.json').read_bytes()
B50=(ROOT/'evidence/bars-t50.json').read_bytes()


def commit(w,b):
    def rev(): return {k:w.status()[k] for k in ('live_revision','draft_revision')}
    w.stage(b,expected_sha256=d.digest(b),**rev())
    p=w.preview(**rev());a=w.review(preview_id=p['preview_id'],receipt_sha256=p['receipt_sha256'],**rev())
    return w.confirm(**a)


class Storage(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name);self.store=s.Store(self.dir)
        self.w=l.LiveWork();self.a=commit(self.w,B0)
        # Test-only clone of immutable in-memory state, to generate competing successors.
        self.fork=l.LiveWork.from_validated_snapshot(s.unseal(s.seal(self.a)))
        self.b=commit(self.w,B50);self.alt=commit(self.fork,B0)

    def first(self): return self.store.save(self.a,expected_archive_sha256=None)['archive_sha256']
    def second(self): return self.store.save(self.b,expected_archive_sha256=self.first())['archive_sha256']
    def child(self,code,*args):
        return subprocess.run([sys.executable,'-B','-c',code,str(self.dir),*args],capture_output=True,text=True,timeout=15)
    def stage_record(self,record,name='candidate.json'):
        p=self.dir/name;p.write_bytes(d.canonical(s.seal(record)));return p

    def test_01_empty(self): self.assertIsNone(self.store.read())
    def test_02_roundtrip(self):
        h=self.first();self.assertEqual(self.store.read(),{'current':self.a,'previous':None,'archive_sha256':h})
    def test_03_previous_retained(self):
        h=self.second();self.assertEqual(self.store.read(),{'current':self.b,'previous':self.a,'archive_sha256':h})
    def test_04_retention(self):
        h=self.second();c=commit(self.w,B0);self.store.save(c,expected_archive_sha256=h)
        r=self.store.read();self.assertEqual((r['current'],r['previous']),(c,self.b))
    def test_05_no_render_on_save_or_read(self):
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')) as m:
            self.second();self.store.read();m.assert_not_called()
    def test_06_exact_retry(self):
        h=self.second();raw=self.store.path.read_bytes()
        self.assertEqual(self.store.save(self.b,expected_archive_sha256='stale'),{'archive_sha256':h,'changed':False})
        self.assertEqual(self.store.path.read_bytes(),raw)
    def test_07_stale_writer(self):
        h=self.first();self.store.save(self.b,expected_archive_sha256=h)
        with self.assertRaises(s.Conflict):self.store.save(self.alt,expected_archive_sha256=h)
        self.assertEqual(self.store.read()['current'],self.b)
    def test_08_wrong_work(self):
        h=self.first();other=commit(l.LiveWork(),B0)
        with self.assertRaises(ValueError):self.store.save(other,expected_archive_sha256=h)
    def test_09_non_genesis(self):
        with self.assertRaises(ValueError):self.store.save(self.b,expected_archive_sha256=None)
    def test_10_tampered_svg(self):
        b={**self.a,'svg':self.a['svg']+b'x'}
        with self.assertRaises(ValueError):self.store.save(b,expected_archive_sha256=None)
    def test_11_tampered_receipt(self):
        b=copy.deepcopy(self.a);b['commit_receipt']['publication_authorized']=True
        with self.assertRaises(ValueError):self.store.save(b,expected_archive_sha256=None)
    def test_12_tampered_session(self):
        b={**self.a,'session':B50}
        with self.assertRaises(ValueError):self.store.save(b,expected_archive_sha256=None)
    def test_13_corrupt_archive_no_overwrite(self):
        self.second();raw=b'{broken';self.store.path.write_bytes(raw)
        with self.assertRaises(ValueError):self.store.read()
        with self.assertRaises(ValueError):self.store.save(self.b,expected_archive_sha256=d.digest(raw))
        self.assertEqual(self.store.path.read_bytes(),raw)
    def test_14_explicit_salvage(self):
        self.second();obj=json.loads(self.store.path.read_bytes());obj['body']['current']['record']['svg']='bad';raw=d.canonical(obj);self.store.path.write_bytes(raw)
        with self.assertRaises(ValueError):self.store.read()
        self.assertEqual(self.store.inspect_previous(),self.a);self.assertEqual(self.store.path.read_bytes(),raw)
    def test_15_corrupt_previous_fail_closed(self):
        self.second();obj=json.loads(self.store.path.read_bytes());obj['body']['previous']['sha256']='bad';obj['sha256']=d.digest(d.canonical(obj['body']));self.store.path.write_bytes(d.canonical(obj))
        with self.assertRaises(ValueError):self.store.read()
        with self.assertRaises(ValueError):self.store.inspect_previous()
    def test_16_oversize(self):
        with self.store.path.open('wb') as f:f.truncate(s.MAX_FILE+1)
        with self.assertRaises(ValueError):self.store.read()
    def test_17_pre_replace_failure(self):
        h=self.first();raw=self.store.path.read_bytes()
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.store.save(self.b,expected_archive_sha256=h)
        self.assertEqual(self.store.path.read_bytes(),raw);self.assertFalse(list(self.dir.glob('.digest-save-*')))
    def test_18_directory_sync_uncertain(self):
        h=self.first()
        with patch.object(self.store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):self.store.save(self.b,expected_archive_sha256=h)
        self.assertEqual(self.store.read()['current'],self.b)
        self.assertFalse(self.store.save(self.b,expected_archive_sha256=h)['changed'])
    def test_19_restart(self):
        h=self.second();r=self.child('import sys,json;from digest_store import Store;v=Store(sys.argv[1]).read();print(json.dumps([v["current"]["commit_id"],v["previous"]["commit_id"],v["archive_sha256"]]))')
        self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout),[self.b['commit_id'],self.a['commit_id'],h])
    def test_20_two_processes_competing(self):
        h=self.first();a=self.stage_record(self.b,'b.json');b=self.stage_record(self.alt,'alt.json')
        script='''import sys,json\nfrom pathlib import Path\nfrom digest_store import Store,unseal,Conflict\ns=Store(sys.argv[1]);v=unseal(json.loads(Path(sys.argv[2]).read_bytes()))\ntry: print(s.save(v,expected_archive_sha256=sys.argv[3])["changed"])\nexcept Conflict: print("conflict")'''
        procs=[subprocess.Popen([sys.executable,'-B','-c',script,str(self.dir),str(p),h],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for p in (a,b)]
        results=[]
        for p in procs:
            out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,0,err);results.append(out.strip())
        self.assertCountEqual(results,['True','conflict']);self.assertIn(self.store.read()['current']['commit_id'],[self.b['commit_id'],self.alt['commit_id']])
    def test_21_process_killed_before_replace(self):
        h=self.first();p=self.stage_record(self.b)
        r=self.child('''import sys,os,signal,json\nfrom pathlib import Path\nimport digest_store as s\ndef kill(*a): os.kill(os.getpid(),signal.SIGKILL)\ns.os.replace=kill\ns.Store(sys.argv[1]).save(s.unseal(json.loads(Path(sys.argv[2]).read_bytes())),expected_archive_sha256=sys.argv[3])''',str(p),h)
        self.assertEqual(r.returncode,-9,r.stderr);self.assertEqual(self.store.read()['current'],self.a)
        self.assertEqual(len(list(self.dir.glob('.digest-save-*'))),1)
    def test_22_process_killed_after_replace(self):
        h=self.first();p=self.stage_record(self.b)
        r=self.child('''import sys,os,signal,json\nfrom pathlib import Path\nimport digest_store as s\nst=s.Store(sys.argv[1]);st._sync_directory=lambda:os.kill(os.getpid(),signal.SIGKILL)\nst.save(s.unseal(json.loads(Path(sys.argv[2]).read_bytes())),expected_archive_sha256=sys.argv[3])''',str(p),h)
        self.assertEqual(r.returncode,-9,r.stderr);self.assertEqual(self.store.read()['current'],self.b)
        self.assertFalse(self.store.save(self.b,expected_archive_sha256=h)['changed'])
    def test_23_old_retry_rejected(self):
        h=self.second();c=commit(self.w,B0);self.store.save(c,expected_archive_sha256=h)
        with self.assertRaises(s.Conflict):self.store.save(self.b,expected_archive_sha256=h)
    def test_24_missing_archive_conflict(self):
        with self.assertRaises(s.Conflict):self.store.save(self.a,expected_archive_sha256='missing')
    def test_25_symlink_archive(self):
        target=self.dir/'target';target.write_bytes(b'unchanged');self.store.path.symlink_to(target)
        with self.assertRaises(OSError):self.store.save(self.a,expected_archive_sha256=None)
        self.assertEqual(target.read_bytes(),b'unchanged')
    def test_26_reject_duplicate_keys(self):
        self.store.path.write_bytes(b'{"body":{},"body":{}}')
        with self.assertRaises(ValueError):self.store.read()

if __name__=='__main__':unittest.main(verbosity=2)
