"""Offline boundary tests with the C1 declared transport double; not artwork."""
from copy import deepcopy
from pathlib import Path
from itertools import count
import tempfile,unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l
import digest_store as s
import digest_recovery as r
import digest_retention as q
import digest_stateful_binding as b
import digest_origin as g
from digest_durable import DurableWork
from test_digest_live import rev,review
from test_e2a_binding import stage,peak,binding,transport_double

class Continuity(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name)
        m=patch.object(d,'preview',side_effect=transport_double);self.render=m.start();self.addCleanup(m.stop)
    def folder(self,name):p=self.root/name;p.mkdir();return p
    def rootwork(self,name,levels):
        w=DurableWork.create_e1(self.folder(name));old=None
        for v in levels:self.commit(w,v,old is not None and v<old);old=v
        return w
    def confirm(self,w):p=w.preview(**rev(w));return w.confirm(**review(w,p))
    def commit(self,w,v,correction=False):stage(w,v,correction=correction);return self.confirm(w)
    def raw(self,w):return w._store.path.read_bytes()
    def fork(self,w,name,revision=None):
        raw=self.raw(w);n=w.current()['revision'];return DurableWork.create_e2a_fork(self.folder(name),raw,expected_sha256=d.digest(raw),revision=n-1 if revision is None else revision,expected_latest_revision=n)
    def inventory(self,raws):
        folder=self.folder('backups');rows=[]
        for i,raw in enumerate(raws):
            name=f'b{i}.json';h=d.digest(raw);r.export_file(raw,folder/name,expected_sha256=h);rows.append({'name':name,'sha256':h,'pinned':False})
        before={p.name:p.read_bytes() for p in folder.iterdir()};out=q.plan(folder,rows)['body'];self.assertEqual(before,{p.name:p.read_bytes() for p in folder.iterdir()});self.assertFalse(out['deletion_authorized']);return out
    def test_exact_historical_fork_no_render(self):
        w=self.rootwork('root',[22,30]);raw=self.raw(w);old=s.parse(raw)[1];f=self.fork(w,'fork');n=self.render.call_count
        self.assertIsNone(f.current());self.assertIsNone(f.origin());self.assertFalse(f._store.path.exists())
        x=self.confirm(f);self.assertEqual(n,self.render.call_count)
        for k in ('session','svg','state','input'):self.assertEqual(x[k],old[k])
        self.assertEqual(binding(x)['schema'],b.FORK_SCHEMA);self.assertEqual(b.historical_binding(binding(x)),binding(old));self.assertEqual(peak(x),22);self.assertNotEqual(x['receipt']['work_id'],old['receipt']['work_id']);self.assertEqual(x['revision'],1);self.assertEqual(self.raw(w),raw)
    def test_previous_non_genesis_fork(self):
        w=self.rootwork('root',[0,22,30]);raw=self.raw(w);old=s.parse(raw)[1];self.assertEqual(old['revision'],2);f=self.fork(w,'fork');n=self.render.call_count;x=self.confirm(f)
        self.assertEqual(binding(x)['source_revision'],2);self.assertEqual(b.historical_binding(binding(x)),binding(old));self.assertEqual(x['state'],old['state']);self.assertEqual(x['svg'],old['svg']);self.assertEqual(x['session'],old['session']);self.assertEqual(n,self.render.call_count)
        self.assertEqual(peak(self.commit(f,5,True)),22);self.assertEqual(peak(w.current()),30)
    def test_fixed_first_draft_and_legacy_guards(self):
        w=self.rootwork('root',[22,30]);raw=self.raw(w);f=self.fork(w,'fork')
        with self.assertRaises(ValueError):stage(f,40)
        with self.assertRaises(ValueError):f.stage_e1(source_instance='a',manual_rows=[],**rev(f))
        for method,kwargs in [(r.genesis_fork_plan,{}),(r.e1_fork_plan,{'expected_latest_revision':2})]:
            with self.assertRaises(ValueError):method(raw,expected_sha256=d.digest(raw),revision=1,**kwargs)
        for h,n,latest in [('0'*64,1,2),(d.digest(raw),0,2),(d.digest(raw),1,3),(d.digest(raw),True,2)]:
            dest=self.folder('bad'+str(len(list(self.root.iterdir()))))
            with self.assertRaises(ValueError):DurableWork.create_e2a_fork(dest,raw,expected_sha256=h,revision=n,expected_latest_revision=latest)
            self.assertEqual(list(dest.iterdir()),[])
    def test_current_fork_and_nested_hold(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork',2);self.assertEqual(peak(self.confirm(f)),30);self.commit(f,31)
        with self.assertRaises(ValueError):self.fork(f,'nested')
    def test_independent_continuation_after_open(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork');self.confirm(f);f=DurableWork.open(f._store.directory);self.assertEqual(peak(self.commit(f,5,True)),22);self.assertEqual(peak(self.commit(f,25)),25);self.assertEqual(peak(self.commit(w,40)),40);self.assertEqual(peak(f.current()),25)
    def test_origin_after_r1_expires_and_recovery(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork');self.confirm(f);origin=f.origin();self.commit(f,5,True);x=self.commit(f,25);raw=self.raw(f);h=d.digest(raw);self.assertEqual(s.parse(raw)[1]['revision'],2);self.assertEqual(f.origin(),origin)
        receipt=r.inspect(raw,expected_sha256=h);self.assertEqual(receipt['fork_continuity_sha256'],g.sha(origin['intent']['e2a_fork']))
        dest=self.folder('restore');r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=x['receipt']['work_id'],expected_revision=3,source_retired=True);rest=DurableWork.open(dest);self.assertEqual(rest.origin(),origin);self.assertEqual(self.raw(rest),raw);self.assertEqual(rest.current(),x)
    def test_pre_replace_fork_failure(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork');p=f.preview(**rev(f));a=review(f,p);n=self.render.call_count
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):f.confirm(**a)
        self.assertIsNone(f.origin());self.assertFalse(f._store.path.exists());self.assertEqual(f.reconcile()['outcome'],'NOT_COMMITTED');f.restage_e2a_fork(**rev(f));self.assertEqual(peak(self.confirm(f)),22);self.assertEqual(self.render.call_count,n)
    def test_post_replace_fork_reconcile(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork');p=f.preview(**rev(f));a=review(f,p);n=self.render.call_count
        with patch.object(f._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):f.confirm(**a)
        self.assertIsNone(f.current());x=f.reconcile()['current'];self.assertEqual(x['svg'],p['svg']);self.assertEqual(f.confirm(**a),x);self.assertEqual(self.render.call_count,n)
    def test_resealed_wrong_origin_floor_rejected(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork');x=self.confirm(f);o=deepcopy(f.origin());o['intent']['e2a_fork']['artistic_floor']['lab-nucleus-00']['evidence_peak']=21
        # Rebind preview and first commit receipt to altered origin; semantic check must still fail.
        x=deepcopy(x);x['receipt']['origin_binding']['intent_sha256']=g.sha(o['intent']);x['receipt_sha256']=g.sha(x['receipt']);x['commit_receipt']['preview_receipt_sha256']=x['receipt_sha256'];x['commit_receipt_sha256']=g.sha(x['commit_receipt']);o['first_commit_receipt']=x['commit_receipt']
        with self.assertRaisesRegex(ValueError,'Historical floor mismatch'):s.parse_envelope(s.archive(s.seal(x),None,origin=o))
    def test_fork_record_without_fork_origin_rejected(self):
        w=self.rootwork('root',[22,30]);f=self.fork(w,'fork');x=self.confirm(f);o=deepcopy(f.origin());o['intent']=g.intent(x['receipt']['work_id']);x=deepcopy(x);x['receipt']['origin_binding']['intent_sha256']=g.sha(o['intent']);x['receipt_sha256']=g.sha(x['receipt']);x['commit_receipt']['preview_receipt_sha256']=x['receipt_sha256'];x['commit_receipt_sha256']=g.sha(x['commit_receipt']);o['first_commit_receipt']=x['commit_receipt']
        with self.assertRaisesRegex(ValueError,'Stateful fork origin mismatch'):s.parse_envelope(s.archive(s.seal(x),None,origin=o))
    def test_valid_retention_root_and_fork(self):
        w=self.rootwork('root',[22,30]);a=self.raw(w);f=self.fork(w,'fork');self.confirm(f);b1=self.raw(f);self.commit(f,5,True);self.commit(f,25);b3=self.raw(f);self.commit(w,40);out=self.inventory([a,b1,b3,self.raw(w)]);self.assertEqual(out['status'],'REVIEW');self.assertEqual(out['issues'],[])
    def test_disjoint_windows_regression(self):
        def make(name,levels):
            ids=count(1)
            with patch.object(l,'_id',side_effect=lambda:format(next(ids),'032x')):return self.rootwork(name,levels)
        a=make('a',[0,22]);b1=make('b',[0,3,4,5,6]);self.assertEqual(a.origin(),b1.origin());self.assertEqual(s.parse(self.raw(a))[0]['revision'],2);self.assertEqual(s.parse(self.raw(b1))[1]['revision'],4)
        out=self.inventory([self.raw(a),self.raw(b1)]);self.assertEqual(out['status'],'HOLD');self.assertIn('OBSERVED_ARTISTIC_CONTINUITY_CONFLICT',[x['reason'] for x in out['issues']])
    def test_valid_disjoint_windows(self):
        w=self.rootwork('root',[0,22]);a=self.raw(w)
        for v in [5,6,30]:self.commit(w,v,v==5)
        out=self.inventory([a,self.raw(w)]);self.assertEqual(out['status'],'REVIEW');self.assertEqual(out['issues'],[])
