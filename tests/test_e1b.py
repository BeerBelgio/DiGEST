import copy
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import chronicle_adapter as c
import digest_ingress as ingress
import digest_watermark as w
import digest_provenance as p
import test_ingress as prior

class E1b(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.E1.setUpClass();cls.f=prior.E1()
    def replace(self,v,name,rev):return self.f.update(v,name,rev)
    def advance(self,name,scope_index=0):
        m,r=self.f.docs(name);s=m['coverage'][scope_index];s['revision']+=1;s['windows'].append(dict(s['windows'][-1],revision=s['revision']));return self.f.pack(m,r)
    def restore(self,v,name,raw=None):
        raw=v.export() if raw is None else raw
        return w.Intake.restore(raw,trusted_checkpoint_sha256=c.sha(raw),body=self.f.inputs[name][0],manifest=self.f.inputs[name][1],trusted_manifest_sha256=self.f.receipts[name],source_instance='fixture-b4')
    def mutate(self,v,m,r,rev):
        b,a,h=self.f.pack(m,r);return v.replace(b,a,trusted_digest=h,source_instance='fixture-b4',expected_revision=rev)
    def test_exact_repeat(self):
        v=w.Intake();self.replace(v,'full',0);b=v.export();self.assertEqual(self.replace(v,'full',1),1);self.assertEqual(v.export(),b)
    def test_omission_and_restore(self):
        v=w.Intake();self.replace(v,'full',0);self.replace(v,'pr-only',1);self.assertEqual(len(c.decode(v.export())['scopes']),6);self.assertEqual(ingress.project(v.current()[1])['selected_records'],5);q=self.restore(v,'pr-only');self.assertEqual(q.export(),v.export());self.assertEqual(self.replace(q,'full',2),3)
    def test_hidden_scope_regression(self):
        v=w.Intake();m,r=self.f.docs('full');idx=next(i for i,s in enumerate(m['coverage']) if s['kind']!='pr');b,a,h=self.advance('full',idx);v.replace(b,a,trusted_digest=h,source_instance='fixture-b4',expected_revision=0);self.replace(v,'pr-only',1);before=v.export();q=self.restore(v,'pr-only');
        for view in (v,q):
            with self.assertRaises(ValueError):self.replace(view,'full',2)
            self.assertEqual(view.export(),before)
    def test_hidden_same_revision_conflict(self):
        v=w.Intake();self.replace(v,'full',0);self.replace(v,'pr-only',1);m,r=self.f.docs();r[next(i for i,x in enumerate(r) if x['kind']!='pr' and x['type']=='observation')]['action']='UPDATED';before=v.export()
        with self.assertRaises(ValueError):self.mutate(v,m,r,2)
        self.assertEqual(v.export(),before)
    def test_hidden_advanced_scope_ok(self):
        v=w.Intake();self.replace(v,'full',0);self.replace(v,'pr-only',1);m,_=self.f.docs();idx=next(i for i,s in enumerate(m['coverage']) if s['kind']!='pr');b,a,h=self.advance('full',idx);self.assertEqual(v.replace(b,a,trusted_digest=h,source_instance='fixture-b4',expected_revision=2),3)
    def test_history_change_at_advance(self):
        v=w.Intake();self.replace(v,'full',0);m,r=self.f.docs();scope=m['coverage'][0];scope['revision']+=1;scope['windows'].append(dict(scope['windows'][-1],revision=scope['revision']));i=next(i for i,x in enumerate(r) if x['scope']==scope['scope'] and x['type']=='observation');r[i]['action']='UPDATED' if r[i]['action']!='UPDATED' else 'FIRST_OBSERVED';before=v.export()
        with self.assertRaises(ValueError):self.mutate(v,m,r,1)
        self.assertEqual(v.export(),before)
    def test_correction_removal_at_advance_held(self):
        v=w.Intake();self.replace(v,'full',0);m,r=self.f.docs();corr=next(x for x in r if x['type']=='correction');scope=next(x for x in m['coverage'] if x['scope']==corr['scope']);scope['revision']+=1;scope['windows'].append(dict(scope['windows'][-1],revision=scope['revision']));r.remove(corr);before=v.export()
        with self.assertRaises(ValueError):self.mutate(v,m,r,1)
        self.assertEqual(v.export(),before)
    def test_correction_append_at_advance(self):
        v=w.Intake();self.replace(v,'full',0);m,r=self.f.docs();corr=next(x for x in r if x['type']=='correction');scope=next(x for x in m['coverage'] if x['scope']==corr['scope']);scope['revision']+=1;scope['windows'].append(dict(scope['windows'][-1],revision=scope['revision']));r.append(dict(corr,id=c.sha(b'new synthetic correction')));self.assertEqual(self.mutate(v,m,r,1),2)
        self.assertEqual(next(x for x in c.decode(v.export())['scopes'] if x['scope']==corr['scope'])['correction_count'],2)
    def test_fresh_process_hidden_regression(self):
        v=w.Intake();m,r=self.f.docs('full');idx=next(i for i,s in enumerate(m['coverage']) if s['kind']!='pr');b,a,h=self.advance('full',idx);v.replace(b,a,trusted_digest=h,source_instance='fixture-b4',expected_revision=0);self.replace(v,'pr-only',1)
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);raw=v.export();(folder/'watermark.json').write_bytes(raw)
            for name in ('pr-only','full'):
                b,a=self.f.inputs[name];(folder/(name+'.body')).write_bytes(b);(folder/(name+'.manifest')).write_bytes(a)
            code="""import sys
from pathlib import Path
import digest_watermark as w
p=Path('.')
v=w.Intake.restore((p/'watermark.json').read_bytes(),trusted_checkpoint_sha256=sys.argv[1],body=(p/'pr-only.body').read_bytes(),manifest=(p/'pr-only.manifest').read_bytes(),trusted_manifest_sha256=sys.argv[2],source_instance='fixture-b4')
try:
    v.replace((p/'full.body').read_bytes(),(p/'full.manifest').read_bytes(),trusted_digest=sys.argv[3],source_instance='fixture-b4',expected_revision=2)
except ValueError:
    assert v.export()==(p/'watermark.json').read_bytes()
    print('HOLD')
else: raise AssertionError('stale scope accepted')
"""
            result=subprocess.run([sys.executable,'-B','-c',code,c.sha(raw),self.f.receipts['pr-only'],self.f.receipts['full']],cwd=td,capture_output=True,text=True,check=True)
            self.assertEqual(result.stdout.strip(),'HOLD')
    def test_no_scope_eviction(self):
        v=w.Intake();self.replace(v,'pr-only',0);before=v.export()
        with patch.object(w,'MAX_SCOPES',1):
            with self.assertRaises(ValueError):self.replace(v,'full',1)
        self.assertEqual(v.export(),before)
    def test_wrong_namespace(self):
        v=w.Intake();self.replace(v,'full',0);before=v.export()
        with self.assertRaises(ValueError):self.replace(v,'local',1)
        self.assertEqual(v.export(),before)
    def test_cas(self):
        v=w.Intake()
        def go(n):
            try:return self.replace(v,n,0)
            except ValueError:return 'conflict'
        with ThreadPoolExecutor(2) as pool:self.assertCountEqual(list(pool.map(go,['full','pr-only'])),[1,'conflict'])
    def test_checkpoint_digest(self):
        v=w.Intake();self.replace(v,'full',0);raw=v.export()
        with self.assertRaises(ValueError):w.Intake.restore(raw+b' ',trusted_checkpoint_sha256=c.sha(raw),body=self.f.inputs['full'][0],manifest=self.f.inputs['full'][1],trusted_manifest_sha256=self.f.receipts['full'],source_instance='fixture-b4')
    def test_checkpoint_source_mismatch(self):
        v=w.Intake();self.replace(v,'full',0)
        with self.assertRaises(ValueError):self.restore(v,'pr-only')
    def test_checkpoint_current_scope_missing(self):
        v=w.Intake();self.replace(v,'full',0);d=c.decode(v.export());d['scopes'].pop()
        with self.assertRaises(ValueError):self.restore(v,'full',c.canonical(d))
    def test_checkpoint_tampered_current_watermark(self):
        v=w.Intake();self.replace(v,'full',0);d=c.decode(v.export());d['scopes'][0]['records_sha256']='0'*64
        with self.assertRaises(ValueError):self.restore(v,'full',c.canonical(d))
    def test_checkpoint_no_raw_rows(self):
        v=w.Intake();self.replace(v,'full',0);doc=c.decode(v.export());self.assertNotIn('body',doc);self.assertTrue(all('observations' not in x and 'windows' not in x and 'records' not in x for x in doc['scopes']))
    def test_seal_all_fixtures(self):
        for n in self.f.receipts:
            with self.subTest(n=n):
                s=self.f.snap(n);raw=p.seal_chronicle(s);doc=p.verify_chronicle_source(raw,trusted_sha256=c.sha(raw),snapshot=s);old=ingress.synthetic_preview(s);self.assertEqual(doc['svg'].encode(),old['svg']);self.assertEqual(doc['session'].encode(),old['session']);self.assertEqual(doc['receipt'],old['receipt'])
    def test_equal_output_unequal_provenance(self):
        a=p.seal_chronicle(self.f.snap('full'));b=p.seal_chronicle(self.f.snap('local'));self.assertNotEqual(c.sha(a),c.sha(b));self.assertEqual(c.decode(a)['svg'],c.decode(b)['svg']);self.assertEqual(c.decode(a)['session'],c.decode(b)['session'])
        with self.assertRaises(ValueError):p.verify_chronicle_source(a,trusted_sha256=c.sha(a),snapshot=self.f.snap('local'))
    def test_no_rerender_validation(self):
        raw=p.seal_chronicle(self.f.snap('full'))
        with patch('digest_session.preview',side_effect=AssertionError('unexpected render')):
            p.verify_chronicle_source(raw,trusted_sha256=c.sha(raw),snapshot=self.f.snap('full'))
    def test_evidence_digest(self):
        raw=p.seal_chronicle(self.f.snap('full'))
        with self.assertRaises(ValueError):p.load(raw+b' ',trusted_sha256=c.sha(raw))
    def test_svg_mismatch(self):
        doc=c.decode(p.seal_chronicle(self.f.snap('full')));doc['svg']+=' ';raw=c.canonical(doc)
        with self.assertRaises(ValueError):p.load(raw,trusted_sha256=c.sha(raw))
    def test_dataset_rehash_mismatch(self):
        doc=c.decode(p.seal_chronicle(self.f.snap('full')));doc['dataset']['metrics'][0]['value']+=1;doc['receipt']['dataset_sha256']=c.sha(c.canonical(doc['dataset']));raw=c.canonical(doc)
        with self.assertRaises(ValueError):p.load(raw,trusted_sha256=c.sha(raw))
    def test_source_rehash_requires_original(self):
        doc=c.decode(p.seal_chronicle(self.f.snap('full')));doc['dataset']['source']['instance']='another';doc['receipt']['source']=copy.deepcopy(doc['dataset']['source']);doc['receipt']['dataset_sha256']=c.sha(c.canonical(doc['dataset']));raw=c.canonical(doc);p.load(raw,trusted_sha256=c.sha(raw))
        with self.assertRaises(ValueError):p.verify_chronicle_source(raw,trusted_sha256=c.sha(raw),snapshot=self.f.snap('full'))
    def test_publication_flag(self):
        doc=c.decode(p.seal_chronicle(self.f.snap('full')));doc['publication_authorized']=True;raw=c.canonical(doc)
        with self.assertRaises(ValueError):p.load(raw,trusted_sha256=c.sha(raw))
    def test_manual(self):
        raw=p.seal_manual([ingress.metric('a','Zero','u',0,'MANUAL_SYNTHETIC')],instance='manual');doc=p.load(raw,trusted_sha256=c.sha(raw));self.assertIsNone(doc['dataset']['source']['receipt']);self.assertIn('Zero: 0',doc['svg'])
    def test_nonfixture_blocked(self):
        m,r=self.f.docs();r[0]['action']='UPDATED';s=self.f.parse(m,r)
        with self.assertRaises(ValueError):p.seal_chronicle(s)

if __name__=='__main__':unittest.main()
