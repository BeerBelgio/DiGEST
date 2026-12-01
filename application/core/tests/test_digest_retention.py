from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_recovery as r
import digest_store as s
import digest_retention as q
from digest_durable import DurableWork
from test_digest_live import B0,B50,prepare

class Retention(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.root=Path(td.name);self.src=self.root/'source';self.src.mkdir();self.folder=self.root/'backups';self.folder.mkdir()
        self.work=DurableWork.create(self.src);self.catalog=[]
    def add(self, data=B0, pinned=False):
        _,a=prepare(self.work,data);self.work.confirm(**a)
        h=self.work.status()['archive_sha256'];raw=r.capture(self.src,expected_archive_sha256=h)['archive']
        name=f'b{len(self.catalog)+1}.json';r.export_file(raw,self.folder/name,expected_sha256=h)
        self.catalog.append({'name':name,'sha256':h,'pinned':pinned});return raw
    def plan(self,**kw):return q.plan(self.folder,self.catalog,**kw)['body']
    def decisions(self,**kw):return [x['decision'] for x in self.plan(**kw)['entries']]
    def test_empty(self):self.assertEqual(self.plan()['status'],'REVIEW');self.assertEqual(self.plan()['entries'],[])
    def test_recent_and_older(self):
        self.add();self.add(B50);self.add();self.assertEqual(self.decisions(),['REVIEW_OLDER','KEEP_RECENT','KEEP_RECENT'])
    def test_pinned(self):
        self.add(pinned=True);self.add();self.add();self.assertEqual(self.decisions(),['KEEP_PINNED','KEEP_RECENT','KEEP_RECENT'])
    def test_read_only_no_render(self):
        self.add();self.add();before={p.name:p.read_bytes() for p in self.folder.iterdir()}
        with patch.object(d,'preview',side_effect=AssertionError('render')),patch.object(s.Store,'save',side_effect=AssertionError('save')):
            a=q.plan(self.folder,self.catalog);b=q.plan(self.folder,list(reversed(self.catalog)))
        self.assertEqual(a,b);self.assertEqual(a['sha256'],d.digest(d.canonical(a['body'])));self.assertFalse(a['body']['deletion_authorized']);self.assertEqual(before,{p.name:p.read_bytes() for p in self.folder.iterdir()})
    def test_budget_advisory_only(self):
        self.add();self.add();self.assertTrue(self.plan(soft_budget=1)['over_soft_budget']);self.assertEqual(self.decisions(soft_budget=1),['KEEP_RECENT','KEEP_RECENT'])
    def test_duplicate_copy_not_new_revision(self):
        self.add();self.add();raw=self.add();h=d.digest(raw);(self.folder/'copy.json').write_bytes(raw);self.catalog.append({'name':'copy.json','sha256':h,'pinned':False})
        self.assertEqual(self.decisions(),['REVIEW_OLDER','KEEP_RECENT','KEEP_RECENT','KEEP_RECENT'])
    def test_missing_holds(self):
        self.add();self.add();(self.folder/'b1.json').unlink();self.assertEqual(self.decisions(),['HOLD']);self.assertEqual(self.plan()['issues'][0]['reason'],'MISSING')
    def test_tamper_holds(self):
        self.add();self.add();(self.folder/'b1.json').write_bytes(b'tamper');self.assertEqual(self.decisions(),['HOLD'])
    def test_orphan_and_unknown_hold(self):
        self.add();(self.folder/'.digest-export-abcd').write_bytes(b'partial');(self.folder/'notes.txt').write_text('keep')
        self.assertEqual(self.decisions(),['HOLD']);self.assertCountEqual([x['reason'] for x in self.plan()['issues']],['ORPHAN_TEMP','UNREGISTERED']);self.assertEqual((self.folder/'notes.txt').read_text(),'keep')
    def test_symlink_refused(self):
        self.add();p=self.folder/'b1.json';p.unlink();p.symlink_to(self.src/'live.json');self.assertEqual(self.plan()['issues'][0]['reason'],'UNSAFE_TYPE_OR_SIZE')
    def test_active_dir_refused(self):
        self.add()
        with self.assertRaises(ValueError):q.plan(self.src,[])
    def test_directory_symlink_refused(self):
        p=self.root/'link';p.symlink_to(self.folder,target_is_directory=True)
        with self.assertRaises(ValueError):q.plan(p,[])
    def test_invalid_catalog(self):
        for row in [{'name':'../x.json','sha256':'0'*64,'pinned':False},{'name':'x.json','sha256':'bad','pinned':False},{'name':'x.json','sha256':'0'*64,'pinned':1}]:
            with self.assertRaises(ValueError):q.plan(self.folder,[row])
        self.add()
        with self.assertRaises(ValueError):q.plan(self.folder,self.catalog*2)
    def test_limits(self):
        self.add()
        with patch.object(q,'MAX_SCAN_BYTES',1),self.assertRaises(ValueError):self.plan(soft_budget=1)
        with self.assertRaises(ValueError):self.plan(keep_latest=1)
        (self.folder/'extra').write_text('x')
        with patch.object(q,'MAX_ENTRIES',1),self.assertRaises(ValueError):self.plan()
    def test_two_independent_works(self):
        self.add();self.add();self.add();other=self.root/'other';other.mkdir();self.work=DurableWork.create(other);self.src=other;self.add();self.assertEqual(self.decisions(),['REVIEW_OLDER','KEEP_RECENT','KEEP_RECENT','KEEP_RECENT'])
    def test_observed_divergent_lineage_holds(self):
        raw=self.add();h=d.digest(raw);other=self.root/'other';other.mkdir()
        r.restore_copy(raw,other,expected_sha256=h,expected_work_id=self.work.status()['work_id'],expected_revision=1,source_retired=True)
        # Deliberately violate retirement in a disposable synthetic test to detect split history.
        self.add(B50);self.work=DurableWork.open(other);self.src=other;self.add(B0)
        self.assertEqual(self.decisions(),['HOLD']*3);self.assertIn('OBSERVED_LINEAGE_CONFLICT',[x['reason'] for x in self.plan()['issues']])
    def test_changed_during_read(self):
        self.add();self.add();original=r.read_backup
        def changed(path,**kw):
            raw=original(path,**kw)
            if path.name=='b1.json':path.write_bytes(b'changed')
            return raw
        with patch.object(r,'read_backup',side_effect=changed):result=self.plan()
        self.assertEqual(result['status'],'HOLD');self.assertIn('CHANGED_DURING_SCAN',[x['reason'] for x in result['issues']])

    def test_pinned_duplicate_older_protected(self):
        raw=self.add(pinned=True);self.add();self.add()
        (self.folder/'copy.json').write_bytes(raw)
        self.catalog.append({'name':'copy.json','sha256':d.digest(raw),'pinned':False})
        self.assertEqual(self.decisions(),['KEEP_PINNED','KEEP_RECENT','KEEP_RECENT','KEEP_PINNED'])

    def genesis(self):
        p=self.root/'genesis';p.mkdir();self.src=p;self.work=DurableWork.create_genesis(p)

    def test_mixed_schema_different_works(self):
        self.add();self.genesis();self.add();self.add(B50);self.add()
        p=self.plan();self.assertEqual(p['status'],'REVIEW')
        self.assertIsNone(p['entries'][0]['origin_sha256'])
        self.assertEqual({e['origin_sha256'] for e in p['entries'][1:]},{d.digest(d.canonical(self.work.origin()))})
        self.assertEqual([e['decision'] for e in p['entries']],['KEEP_RECENT','REVIEW_OLDER','KEEP_RECENT','KEEP_RECENT'])

    def test_genesis_after_first_revision_ages_out(self):
        self.genesis();self.add();self.add();raw=self.add()
        c,p,o=s.parse_envelope(raw);self.assertEqual((c['revision'],p['revision']),(3,2))
        plan=self.plan();self.assertEqual(plan['status'],'REVIEW');self.assertEqual(len({x['origin_sha256'] for x in plan['entries']}),1)
        self.assertEqual(o,self.work.origin())

    def _conflicting_identity(self, *, legacy):
        # Simulate a work-ID collision only at construction in isolated dirs.
        # All archives otherwise come from genuine stage/preview/confirm/export.
        import digest_live as live
        self.genesis();first=self.add();wid=self.work.status()['work_id']
        other=self.root/'collision';other.mkdir();self.src=other
        with patch.object(live,'_id',return_value=wid):
            self.work=(DurableWork.create if legacy else DurableWork.create_genesis)(other)
        for data in (B50,B0,B50,B0):self.add(data)
        # Keep revision 1 of the first work and 4 of the other (prev=3).
        for n in ('b2.json','b3.json','b4.json'):(self.folder/n).unlink()
        self.catalog=[self.catalog[0],self.catalog[4]]
        self.assertEqual(self.decisions(),['HOLD','HOLD'])
        self.assertIn('OBSERVED_LINEAGE_CONFLICT',[x['reason'] for x in self.plan()['issues']])

    def test_origin_conflict_disjoint_revisions(self):
        self._conflicting_identity(legacy=False)

    def test_mixed_schema_same_work_disjoint_holds(self):
        self._conflicting_identity(legacy=True)

    def test_fork_independent_when_source_backup_absent(self):
        from test_digest_origin import first_fork
        self.genesis();raw=self.add();source_origin=self.work.origin();source_id=self.work.status()['work_id']
        p=self.root/'branch';p.mkdir();self.work=DurableWork.create_fork(p,raw,expected_sha256=d.digest(raw),revision=1);self.src=p
        first_fork(self.work);o=self.work.origin()
        self.add(B50);self.add();self.add(B50)
        (self.folder/'b1.json').unlink();self.catalog=self.catalog[1:]
        plan=self.plan();self.assertEqual(plan['status'],'REVIEW')
        self.assertEqual([x['decision'] for x in plan['entries']],['REVIEW_OLDER','KEEP_RECENT','KEEP_RECENT'])
        self.assertEqual({x['origin_sha256'] for x in plan['entries']},{d.digest(d.canonical(o))})
        self.assertEqual(o['intent']['source']['source_work_id'],source_id)
        self.assertEqual(o['intent']['source']['source_origin_sha256'],d.digest(d.canonical(source_origin)))

    def test_origin_tamper_holds(self):
        from test_digest_origin import mutate
        self.genesis();self.add();raw=self.add()
        corrupted=mutate(raw,lambda b:b['origin']['first_commit_receipt'].__setitem__('commit_id','0'*32))
        (self.folder/'b2.json').write_bytes(corrupted);self.catalog[1]['sha256']=d.digest(corrupted)
        self.assertEqual(self.decisions(),['HOLD']);self.assertIn('INVALID_OR_UNREADABLE',[x['reason'] for x in self.plan()['issues']])
