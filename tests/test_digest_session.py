"""Integrated D1 regression tests, runnable without Studio37 font resources."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import digest_session as d

HIST = json.loads((d.ROOT/'evidence/snapshot-hashes.json').read_bytes())

def fixture(name):
    return d.contract.strict_load((d.ROOT/'runtime/fixtures'/f'{name}.json').read_bytes())

def retained_anchor():
    doc=fixture('initial');state=copy.deepcopy(HIST['regression']['state'])
    for row in doc['nuclei']:
        state['projects'][row['id']]['phase']=row['phase']
    return d.make_anchor(doc,state)

class Session(unittest.TestCase):
    def setUp(self):
        self.s = d.mapping.demo()
        self.a = d.make_anchor(fixture('initial'),HIST['initial']['state'])
        self.bars = copy.deepcopy(self.s)
        self.bars['preset'] = d.mapping.bar_preset()

    def load(self, b):
        return d.load(b,expected_sha256=d.digest(b))

    def plan(self, s=None, a=None):
        b = d.build(self.s if s is None else s,self.a if a is None else a)
        return d.plan(b,expected_sha256=d.digest(b))

    def preview(self, b):
        return d.preview(b,expected_sha256=d.digest(b))

    def test_sealed_session_compatibility(self):
        expected = {
            0: ('284004a5a630068c39e720c937eae794928054cdc78fd36a4af266c4efc4f08e','aa81ab1105ad8f483d3bad6375e938e7cbebbaf0f2ab1ae68ba28ecca93337fd','be062832d02d3808475dadce4feed4d2e36b4f032cdbebeb0e9f3b822c54ca89'),
            50: ('73937557f91f5a0d5a9187446b1d266268a460f5cb7a759ee149e5c2f19cbef5','26923e2c185858a932142f5f67b8c84baa317d5cd974062d53f72b078488e174','975ee7757fbd5fb533602d8e9373b777237c61a16bb533702115fd481fe22fcd'),
        }
        for t,(session,svg,stateful) in expected.items():
            self.bars['timeline']['tick']=self.s['timeline']['tick']=t
            b=d.build(self.bars);self.assertEqual(d.digest(b),session)
            self.assertEqual(self.preview(b)['receipt']['svg_sha256'],svg)
            self.assertEqual(d.digest(d.build(self.s,self.a)),stateful)
        self.s['timeline']['tick']=0
        retained=retained_anchor()
        self.assertEqual(d.digest(d.build(self.s,retained)),'3e2e345c32a7ecbc1c309f1eca4278f7949979ca904e8a3d8ab5e7f77b3fcdc5')

    def test_roundtrip_both(self):
        for b in (d.build(self.bars),d.build(self.s,self.a)):
            x=self.load(b)
            self.assertEqual(d.build(x['mapping_session'],x['anchor']),b)

    def test_original_bars_and_zero_missing(self):
        b=d.build(self.bars);r=self.preview(b)
        self.assertEqual(r['svg'],d.mapping.preview(self.bars)['svg'])
        self.assertIsNone(r['state']);self.assertEqual(r['mapped']['bar:1'],0)
        self.assertIsNone(r['mapped']['bar:4'])

    def test_seek_stateless(self):
        outputs=[]
        for t in (0,50,0,50):
            self.bars['timeline']['tick']=t
            outputs.append(self.preview(d.build(self.bars))['receipt']['svg_sha256'])
        self.assertEqual(outputs[0],outputs[2]);self.assertEqual(outputs[1],outputs[3])
        self.assertNotEqual(outputs[0],outputs[1])

    def test_seek_stateful_plan(self):
        outputs=[]
        for t in (0,50,0,50):
            self.s['timeline']['tick']=t;outputs.append(self.plan())
        self.assertEqual(outputs[0],outputs[2]);self.assertEqual(outputs[1],outputs[3])
        self.assertNotEqual(outputs[0]['input'],outputs[1]['input'])
        self.assertTrue(all(x['previous']==self.a['state'] for x in outputs))

    def test_identical_input_different_memory(self):
        r=self.plan();q=self.plan(a=retained_anchor())
        self.assertEqual(r['input'],q['input']);self.assertNotEqual(r['previous'],q['previous'])
        self.assertNotEqual(r['receipt']['previous_state_sha256'],q['receipt']['previous_state_sha256'])

    def test_unmapped_and_pid(self):
        a=fixture('advance');a['nuclei'].reverse()
        p=self.plan(a=d.make_anchor(a,HIST['advance']['state']))
        self.assertEqual(p['input']['counts']['RELEASES'],4)
        self.assertEqual(p['input']['nuclei'][-1]['observed'],0)
        self.assertTrue(p['input']['nuclei'][-1]['mixed'])

    def test_wrong_renderer_anchor(self):
        for s,a in [(self.bars,self.a),(self.s,None)]:
            with self.assertRaises(ValueError):d.build(s,a)
        b=d.build(self.bars)
        with self.assertRaises(ValueError):d.plan(b,expected_sha256=d.digest(b))

    def test_bad_digest_and_duplicate_keys(self):
        with self.assertRaises(ValueError):d.load(d.build(self.bars),expected_sha256='0'*64)
        for b in (b'{"schema":"a","schema":"b"}',b' '* (d.MAX_BYTES+1)):
            with self.assertRaises(ValueError):self.load(b)

    def test_component_tamper(self):
        for b in (d.build(self.bars),d.build(self.s,self.a)):
            doc=self.load(b);doc['mapping_session']['timeline']['tick']=50
            with self.assertRaises(ValueError):self.load(d.canonical(doc))

    def test_forged_inconsistent_anchor(self):
        a=copy.deepcopy(self.a);a['state']['projects']['lab-nucleus-00']['biomass']=.9
        a['state_sha256']=d.digest(d.canonical(a['state']))
        with self.assertRaises(ValueError):d.build(self.s,a)

    def test_unknown_mapping_and_publication(self):
        x=self.load(d.build(self.s,self.a));x['publication_authorized']=True
        with self.assertRaises(ValueError):self.load(d.canonical(x))
        self.s['preset']['rules'][0]['source']='unknown'
        with self.assertRaises(ValueError):d.build(self.s,self.a)

    def test_source_scope(self):
        self.bars['dataset']['source']='chronicle'
        with self.assertRaises(ValueError):d.build(self.bars)

    def test_full_render_fail_closed_before_dispatch(self):
        b=d.build(self.s,self.a)
        with tempfile.TemporaryDirectory() as td, patch.object(d,'SOURCE_MANIFEST',Path(td)/'missing'), patch.object(d.registry,'render') as render:
            # Missing manifest prevents execution; do not mock an actual render PASS.
            with self.assertRaises((ValueError,FileNotFoundError)):self.preview(b)
            render.assert_not_called()
        with patch.object(d,'verify_runtime',side_effect=ValueError('preflight failed')), patch.object(d.registry,'render') as render:
            with self.assertRaisesRegex(ValueError,'preflight failed'):self.preview(b)
            render.assert_not_called()

    def test_no_mutation(self):
        before=copy.deepcopy((self.s,self.a));p=self.plan();p['previous']['projects'].clear()
        self.assertEqual((self.s,self.a),before);self.assertEqual(self.plan()['previous'],self.a['state'])

    def test_fresh_process(self):
        with tempfile.TemporaryDirectory() as td:
            for b in (d.build(self.bars),d.build(self.s,self.a)):
                p=Path(td)/'session.json';p.write_bytes(b)
                script='import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import digest_session as d;b=Path(sys.argv[2]).read_bytes();print(d.load(b,expected_sha256=sys.argv[3])["engine"]["renderer"])'
                r=subprocess.run([sys.executable,'-I','-B','-c',script,str(d.ROOT),str(p),d.digest(b)],cwd=td,capture_output=True,text=True,check=True)
                self.assertEqual(r.stdout.strip(),self.load(b)['engine']['renderer'])
                self.assertEqual(list(Path(td).iterdir()),[p])

if __name__=='__main__':unittest.main(verbosity=2)
