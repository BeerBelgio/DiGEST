import copy
import json
import os
from pathlib import Path
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree as ET
import chronicle_adapter as c
import digest_ingress as d

FIXTURE_SHA='5202fc4371461fed317dea6548d6f9ec59e430f29e75614b6a4e388952f90c80'
RECEIPTS_SHA='22a436c1c59d18988ca33ad71c0f956e793c3819b5e63372cde90142dd00d80e'

class E1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=Path(os.environ['E1_FIXTURE']); receipts=Path(os.environ['E1_RECEIPTS']).read_bytes()
        assert c.sha(path.read_bytes())==FIXTURE_SHA and c.sha(receipts)==RECEIPTS_SHA
        cls.receipts=json.loads(receipts);cls.inputs={}
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            manifest=z.read('fixture/SHA256SUMS.txt').decode().splitlines()
            names={n for n in z.namelist() if n!='fixture/SHA256SUMS.txt'}
            checked=set()
            for line in manifest:
                h,p=line.split('  ',1);name='fixture/'+p
                assert c.sha(z.read(name))==h;checked.add(name)
            assert checked==names and len(names)==18
            assert z.read('fixture/receipts.json')==receipts
            for name in cls.receipts:
                p='fixture/snapshots/'+name+'/'
                cls.inputs[name]=(z.read(p+'body.ndjson'),z.read(p+'manifest.json'))
    def snap(self,name,instance='fixture-b4'):
        return c.load(*self.inputs[name],trusted_digest=self.receipts[name],source_instance=instance)
    def update(self,view,name,rev,instance='fixture-b4'):
        return view.replace(*self.inputs[name],trusted_digest=self.receipts[name],source_instance=instance,expected_revision=rev)
    def docs(self,name='full'):
        m,r=self.snap(name).documents();return m,list(r)
    def pack(self,m,r):
        body=b''.join(c.canonical(x)+b'\n' for x in r);m=copy.deepcopy(m);m['record_count']=len(r);m['data_sha256']=c.sha(body)
        manifest=c.canonical(m)+b'\n';return body,manifest,c.sha(manifest)
    def parse(self,m,r):
        b,m,h=self.pack(m,r);return c.load(b,m,trusted_digest=h,source_instance='fixture-b4')
    def vals(self,name,kind=None):
        return [r['value'] for r in d.project(self.snap(name),kind=kind)['dataset']['metrics']]
    def test_all_five_snapshots(self):
        for name,scopes,count,mode in [('full',6,25,'pseudonymous'),('local',6,25,'local'),('pr-only',1,5,'pseudonymous'),('branch-replay',1,4,'local'),('covered-empty',1,0,'local')]:
            with self.subTest(name=name):
                m,r=self.snap(name).documents();self.assertEqual((len(m['coverage']),len(r),m['mode']),(scopes,count,mode))
    def test_export_counts(self):
        self.assertEqual(self.vals('full'),[24,1,0,None]);self.assertEqual(self.vals('local'),[24,1,0,None]);self.assertEqual(self.vals('pr-only'),[4,1,0,None]);self.assertEqual(self.vals('branch-replay'),[4,0,1,None])
    def test_covered_empty(self):
        p=d.project(self.snap('covered-empty'),kind='run');self.assertEqual(self.vals('covered-empty','run'),[0,0,0,None]);self.assertTrue(p['coverage'][0]['windows'][0]['gaps'])
    def test_omitted_scope(self):
        p=d.project(self.snap('pr-only'),kind='run');self.assertEqual(self.vals('pr-only','run'),[None]*4);self.assertIsNone(p['selected_records']);self.assertIsNone(p['action_counts']);self.assertEqual(p['coverage'],[])
    def test_distinct_actions(self):
        p=d.project(self.snap('branch-replay'));self.assertEqual(p['action_counts'],{'FIRST_OBSERVED':2,'REMOVED':1,'REVIEW_REQUIRED':1});self.assertEqual(d.project(self.snap('full'))['action_counts']['UNREACHABLE'],2)
    def test_correction_is_not_observation(self):
        m,r=self.docs();self.assertEqual(sum(x['type']=='correction' for x in r),1);self.assertEqual(sum(x['type']=='observation' for x in r),24)
    def test_repeated_import(self):
        v=d.Intake();self.assertEqual(self.update(v,'full',0),1);original=v.current();self.assertEqual(self.update(v,'full',1),1);self.assertEqual(v.current(),original)
    def test_subset_replacement(self):
        v=d.Intake();self.update(v,'full',0);self.assertEqual(self.update(v,'pr-only',1),2);self.assertEqual(d.project(v.current()[1])['selected_records'],5);self.assertEqual(self.update(v,'full',2),3)
    def test_mode_conflict(self):
        v=d.Intake();self.update(v,'full',0);before=v.current()
        with self.assertRaises(ValueError):self.update(v,'local',1)
        self.assertEqual(v.current(),before)
    def test_archive_conflict(self):
        v=d.Intake();self.update(v,'local',0,'archive-one');before=v.current()
        with self.assertRaises(ValueError):self.update(v,'local',1,'archive-two')
        self.assertEqual(v.current(),before)
    def test_wrong_lineage(self):
        v=d.Intake();self.update(v,'full',0);m,r=self.docs();m['lineage']='0'*64;b,m,h=self.pack(m,r)
        with self.assertRaises(ValueError):v.replace(b,m,trusted_digest=h,source_instance='fixture-b4',expected_revision=1)
    def test_stale_cas(self):
        v=d.Intake();self.update(v,'full',0);before=v.current()
        with self.assertRaises(ValueError):self.update(v,'pr-only',0)
        self.assertEqual(v.current(),before)
    def test_coverage_regression(self):
        v=d.Intake();self.update(v,'covered-empty',0);m,r=self.docs('covered-empty');entry=m['coverage'][0];entry['revision']=2;entry['windows'].append(dict(entry['windows'][0],revision=2));b,m,h=self.pack(m,r);v.replace(b,m,trusted_digest=h,source_instance='fixture-b4',expected_revision=1)
        before=v.current()
        with self.assertRaises(ValueError):self.update(v,'covered-empty',2)
        self.assertEqual(v.current(),before)
    def test_same_revision_conflict(self):
        v=d.Intake();self.update(v,'full',0);m,r=self.docs();r[0]['action']='UPDATED';b,m,h=self.pack(m,r);before=v.current()
        with self.assertRaises(ValueError):v.replace(b,m,trusted_digest=h,source_instance='fixture-b4',expected_revision=1)
        self.assertEqual(v.current(),before)
    def test_concurrent_cas(self):
        v=d.Intake()
        def go(n):
            try:return self.update(v,n,0)
            except ValueError:return 'conflict'
        with ThreadPoolExecutor(2) as pool:out=list(pool.map(go,['full','pr-only']))
        self.assertCountEqual(out,[1,'conflict'])
    def test_body_tamper(self):
        b,m=self.inputs['full'];v=d.Intake();self.update(v,'pr-only',0);before=v.current()
        with self.assertRaises(ValueError):v.replace(b+b'\n',m,trusted_digest=self.receipts['full'],source_instance='fixture-b4',expected_revision=1)
        self.assertEqual(v.current(),before)
    def test_untrusted_receipt(self):
        with self.assertRaises(ValueError):c.load(*self.inputs['full'],trusted_digest='0'*64,source_instance='fixture-b4')
    def test_unknown_schema(self):
        m,r=self.docs();m['schema']='chronicle-projection/9'
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_duplicate_ids(self):
        m,r=self.docs();r.append(copy.deepcopy(r[0]))
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_invalid_chain(self):
        m,r=self.docs();row=next(x for x in r if x.get('previous'));row['previous']=None
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_invalid_correction(self):
        m,r=self.docs();row=next(x for x in r if x['type']=='correction');row['target']=r[0]['id']
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_invalid_time(self):
        m,r=self.docs();r[0]['observed_at']='2026-02-30T00:00:00Z'
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_source_time_later(self):
        m,r=self.docs();r[0]['source_at']='2027-01-01T00:00:00Z'
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_missing_coverage(self):
        m,r=self.docs();m['coverage'][0]['windows'].pop()
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_duplicate_key(self):
        b,m=self.inputs['full'];m=b'{"schema":"duplicate",'+m[1:]
        with self.assertRaises(ValueError):c.load(b,m,trusted_digest=c.sha(m),source_instance='fixture-b4')
    def test_extra_fields(self):
        m,r=self.docs();r[0]['raw']='private'
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_limits(self):
        with self.assertRaises(ValueError):c.load(b'x'*(c.BYTE_CAP+1),b'',trusted_digest=c.sha(b''),source_instance='fixture-b4')
    def test_unknown_gap(self):
        m,r=self.docs();m['coverage'][0]['windows'][0]['gaps'].append('INVENTED')
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_noncanonical(self):
        b,m=self.inputs['full'];m=b' '+m
        with self.assertRaises(ValueError):c.load(b,m,trusted_digest=c.sha(m),source_instance='fixture-b4')
    def test_boolean_record_count(self):
        b,m=self.inputs['covered-empty'];doc=json.loads(m);doc['record_count']=False;m=c.canonical(doc)+b'\n'
        with self.assertRaises(ValueError):c.load(b,m,trusted_digest=c.sha(m),source_instance='fixture-b4')
    def test_missing_final_newline(self):
        b,m=self.inputs['full'];b=b[:-1];doc=json.loads(m);doc['data_sha256']=c.sha(b);m=c.canonical(doc)+b'\n'
        with self.assertRaises(ValueError):c.load(b,m,trusted_digest=c.sha(m),source_instance='fixture-b4')
    def test_coverage_kind_mismatch(self):
        m,r=self.docs();r[0]['kind']='run'
        with self.assertRaises(ValueError):self.parse(m,r)
    def test_future_revision_conflict(self):
        v=d.Intake();self.update(v,'full',0);m,r=self.docs();scope=m['coverage'][0];scope['revision']+=1;scope['windows'].append(dict(scope['windows'][-1],revision=scope['revision']));r[0]['action']='UPDATED';b,m,h=self.pack(m,r);before=v.current()
        with self.assertRaises(ValueError):v.replace(b,m,trusted_digest=h,source_instance='fixture-b4',expected_revision=1)
        self.assertEqual(v.current(),before)
    def test_approved_next_revision(self):
        v=d.Intake();self.update(v,'full',0);m,r=self.docs();scope=m['coverage'][0];scope['revision']+=1;scope['windows'].append(dict(scope['windows'][-1],revision=scope['revision']));b,m,h=self.pack(m,r)
        self.assertEqual(v.replace(b,m,trusted_digest=h,source_instance='fixture-b4',expected_revision=1),2)
        self.assertEqual(d.project(v.current()[1])['selected_records'],25)
    def test_receipt_identity_vs_equal_image(self):
        a=d.synthetic_preview(self.snap('full'));b=d.synthetic_preview(self.snap('local'))
        self.assertEqual(a['svg'],b['svg']);self.assertNotEqual(a['receipt']['source'],b['receipt']['source']);self.assertNotEqual(a['receipt']['dataset_sha256'],b['receipt']['dataset_sha256'])
    def test_immutable_view(self):
        s=self.snap('full');m,r=s.documents();m['coverage'].clear();r[0]['action']='x';self.assertEqual(len(s.documents()[0]['coverage']),6);self.assertEqual(s.documents()[1][0]['action'],'FIRST_OBSERVED')
    def test_actual_signal_bars(self):
        for name in self.receipts:
            with self.subTest(name=name):
                s=self.snap(name);out=d.synthetic_preview(s);again=d.synthetic_preview(s)
                self.assertEqual(out,again);self.assertIsNone(out['state']);self.assertFalse(out['receipt']['publication_authorized']);self.assertEqual(out['receipt']['source']['receipt'],self.receipts[name]);self.assertEqual(out['receipt']['renderer_receipt']['svg_sha256'],c.sha(out['svg']));root=ET.fromstring(out['svg']);desc=root.find('{http://www.w3.org/2000/svg}desc').text;self.assertIn('Real source occurrences: unavailable',desc)
    def test_real_input_render_blocked(self):
        m,r=self.docs();r[0]['action']='UPDATED';s=self.parse(m,r);self.assertEqual(d.project(s)['selected_records'],25)
        with self.assertRaises(ValueError):d.synthetic_preview(s)
    def test_manual_independent(self):
        rows=[d.metric('a','Manual zero','units',0,'MANUAL_SYNTHETIC'),d.metric('b','Unknown','units',None,'MANUAL_MISSING')];out=d.manual_preview(rows,instance='manual-demo');self.assertIsNone(out['receipt']['source']['receipt']);self.assertIn(b'Manual zero: 0',out['svg']);self.assertIn(b'Unknown: unavailable',out['svg'])
    def test_manual_provenance_mismatch(self):
        with self.assertRaises(ValueError):d.manual([d.metric('a','X','u',2,'OBSERVED_EXPORT_COUNT')],instance='manual-demo')

if __name__=='__main__':unittest.main()
