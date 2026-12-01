"""E2c local transport tests, real Bars and declared Studio37 double."""
from copy import deepcopy
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_retention as q
import digest_mapping_binding as m
from digest_durable import DurableWork
from test_digest_live import rev,review
from test_e2b_binding import preview,changed,commit,stage,bound
import test_e2b_mapping as fixture

class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        f=fixture.Mapping();f.setUp();self.v,self.bars,self.studio=f.view,f.p,f.studio()
        p=patch.object(d,'preview',side_effect=preview);self.render=p.start();self.addCleanup(p.stop)
    def folder(self,n):p=self.root/n;p.mkdir();return p
    def work(self,n,p):return DurableWork.create_e2b(self.folder(n),preset=p,source_instance=self.v['source']['instance'])
    def raw(self,w):return w._store.path.read_bytes()
    def fork(self,w,name,revision,latest):
        raw=self.raw(w);return DurableWork.create_e2c_fork(self.folder(name),raw,expected_sha256=d.digest(raw),revision=revision,expected_latest_revision=latest)
    def accept(self,f,selected):
        n=self.render.call_count;out=f.preview(**rev(f));a=review(f,out);x=f.confirm(**a)
        self.assertEqual(self.render.call_count,n);self.assertEqual(f.confirm(**a),x)
        for k in ('session','svg','state','input'):self.assertEqual(x[k],selected[k])
        self.assertEqual(m.historical_binding(bound(x)),bound(selected));self.assertNotEqual(x['receipt']['work_id'],selected['receipt']['work_id']);self.assertEqual(s.parse(self.raw(f))[0],x)
        return x
    def test_both_forks_and_reopen(self):
        for name,p in [('bars',self.bars),('studio',self.studio)]:
            w=self.work(name,p);x,_=commit(w,self.v,p);y,_=commit(w,changed(self.v,22,4),p);z,_=commit(w,changed(self.v,30,5),p);raw=self.raw(w)
            f=self.fork(w,name+'-fork',2,3)
            with self.assertRaises(ValueError):stage(f,self.v,p)
            h=self.accept(f,y);f=DurableWork.open(self.root/(name+'-fork'));self.assertEqual(f.current(),h);self.assertEqual(f.origin()['intent']['e2b_pin'],w.origin()['intent']['e2b_pin'])
            bad=deepcopy(p);bad['id']='other'
            with self.assertRaises(ValueError):stage(f,self.v,bad)
            a,_=commit(f,self.v,p,name=='studio');b,_=commit(f,changed(self.v,25,4),p)
            self.assertEqual(self.raw(w),raw);self.assertEqual(s.parse(self.raw(f))[1]['revision'],2);self.assertEqual(f.origin()['intent']['source']['source_revision'],2)
            if name=='studio':self.assertEqual([v['state']['projects']['lab-nucleus-00']['evidence_peak'] for v in (h,a,b,z)],[22,22,25,30])
            else:self.assertIsNone(b['state'])
            rr=self.raw(f);dst=self.folder(name+'-restore');r.restore_copy(rr,dst,expected_sha256=d.digest(rr),expected_work_id=b['receipt']['work_id'],expected_revision=3,source_retired=True);self.assertEqual(DurableWork.open(dst).current(),b)
            with self.assertRaises(ValueError):self.fork(f,name+'-nested',3,3)
    def test_pins_and_expired(self):
        w=self.work('bars',self.bars)
        for n in (5,6,7):commit(w,changed(self.v,n),self.bars)
        raw=self.raw(w)
        for h,n,latest in [('0'*64,2,3),(d.digest(raw),1,3),(d.digest(raw),2,2),(d.digest(raw),True,3)]:
            with self.assertRaises(ValueError):r.e2c_fork_plan(raw,expected_sha256=h,revision=n,expected_latest_revision=latest)
    def test_retention_windows_both(self):
        for name,p in [('bars',self.bars),('studio',self.studio)]:
            w=self.work(name,p);folder=self.folder(name+'-backups');catalog=[]
            def export(n):
                raw=self.raw(w);h=d.digest(raw);r.export_file(raw,folder/n,expected_sha256=h);catalog.append(dict(name=n,sha256=h,pinned=False))
            for i,n in enumerate((5,6,7,8,9)):
                commit(w,changed(self.v,n),p)
                if i in (0,4):export(str(i)+'.json')
            before={x.name:x.read_bytes() for x in folder.iterdir()};out=q.plan(folder,catalog)['body'];self.assertEqual(out['status'],'REVIEW');self.assertFalse(out['deletion_authorized']);self.assertEqual(before,{x.name:x.read_bytes() for x in folder.iterdir()})
    def test_observed_gap_regression(self):
        w=self.work('studio',self.studio);a,_=commit(w,changed(self.v,22,4),self.studio)
        other=self.work('other',self.studio);b,_=commit(other,self.v,self.studio);b,_=commit(other,changed(self.v,6),self.studio)
        with self.assertRaises(ValueError):m.observed_follows(a,b,3)
    def test_fork_tamper(self):
        w=self.work('bars',self.bars);a,_=commit(w,self.v,self.bars);b,_=commit(w,changed(self.v,7),self.bars);f=self.fork(w,'fork',2,2);x=self.accept(f,b)
        for k,v in [('source_revision',1),('historical_evidence_sha256','0'*64),('preset',self.studio)]:
            z=bound(x)|{k:v}
            with self.assertRaises(ValueError):m.validate(z,x['session'],x['svg'],x['receipt']['d1_receipt'],state=x['state'],base_revision=0)
    def test_retention_rejects_disjoint_regression(self):
        from itertools import count
        import digest_live as l
        def make(name,levels):
            ids=count(1)
            with patch.object(l,'_id',side_effect=lambda:format(next(ids),'032x')):
                w=self.work(name,self.studio)
                for n in levels:commit(w,changed(self.v,n),self.studio)
                return w
        a=make('a',[5,22]);b=make('b',[5,6,7,8,9]);self.assertEqual(a.origin(),b.origin())
        folder=self.folder('backups');rows=[]
        for name,w in [('a.json',a),('b.json',b)]:
            raw=self.raw(w);h=d.digest(raw);r.export_file(raw,folder/name,expected_sha256=h);rows.append(dict(name=name,sha256=h,pinned=False))
        out=q.plan(folder,rows)['body'];self.assertEqual(out['status'],'HOLD');self.assertIn('OBSERVED_ARTISTIC_CONTINUITY_CONFLICT',[i['reason'] for i in out['issues']]);self.assertFalse(out['deletion_authorized'])
    def test_fork_pre_and_post_replace(self):
        w=self.work('bars',self.bars);a,_=commit(w,self.v,self.bars);b,_=commit(w,changed(self.v,7),self.bars)
        f=self.fork(w,'pre',1,2);out=f.preview(**rev(f));approval=review(f,out);n=self.render.call_count
        with patch.object(s.os,'replace',side_effect=OSError('injected')):
            with self.assertRaises(OSError):f.confirm(**approval)
        self.assertEqual(f.reconcile()['outcome'],'NOT_COMMITTED');self.assertIsNone(f.current());f.restage_e2c_fork(**rev(f));self.accept(f,a)
        g=self.fork(w,'post',2,2);out=g.preview(**rev(g));approval=review(g,out)
        with patch.object(g._store,'_sync_directory',side_effect=OSError('injected')):
            with self.assertRaises(s.UncertainCommit):g.confirm(**approval)
        x=g.reconcile()['current'];self.assertEqual(x['svg'],b['svg']);self.assertEqual(g.confirm(**approval),x);self.assertEqual(self.render.call_count,n)
    def test_resealed_origin_binding_tamper(self):
        import digest_origin as g
        w=self.work('studio',self.studio);a,_=commit(w,self.v,self.studio);b,_=commit(w,changed(self.v,22),self.studio);f=self.fork(w,'fork',2,2);x=self.accept(f,b)
        o=deepcopy(f.origin());o['intent']['e2c_fork']['artistic_floor']['lab-nucleus-00']['evidence_peak']=21
        x=deepcopy(x);x['receipt']['origin_binding']['intent_sha256']=g.sha(o['intent']);x['receipt_sha256']=g.sha(x['receipt']);x['commit_receipt']['preview_receipt_sha256']=x['receipt_sha256'];x['commit_receipt_sha256']=g.sha(x['commit_receipt']);o['first_commit_receipt']=x['commit_receipt']
        with self.assertRaisesRegex(ValueError,'Historical mapping floor mismatch'):s.parse(s.archive(s.seal(x),None,origin=o))
