import unittest
from copy import deepcopy
from pathlib import Path
import chronicle_adapter as c
import digest_ingress as i
import digest_session as d
import digest_stateful_binding as sb
from e2b_mapping import compile_plan,verify_plan,SCHEMA

class Mapping(unittest.TestCase):
    def setUp(self):
        self.view=i.manual([i.metric('activity','Activity','units',5,'MANUAL_SYNTHETIC'),i.metric('cycles','Cycles','units',2,'MANUAL_SYNTHETIC'),i.metric('unknown','Unknown','units',None,'MANUAL_MISSING')],instance='e2b-synthetic')
        self.p={'schema':SCHEMA,'id':'bars','revision':1,'renderer':'signal-bars','rules':[{'source':'activity','unit':'units','target':'bar:1','gain':2,'missing':'PROPAGATE_NULL'},{'source':'unknown','unit':'units','target':'bar:2','gain':1,'missing':'PROPAGATE_NULL'}],'excluded':[{'source':'cycles','reason':'not shown'}]}
        self.anchor=sb.template()['anchor']
    def studio(self):
        p=deepcopy(self.p);p.update(id='garden',renderer='studio37',rules=[{'source':'activity','unit':'units','target':'nucleus:0:observed','gain':1,'missing':'HOLD'},{'source':'cycles','unit':'units','target':'nucleus:0:cycles','gain':1,'missing':'HOLD'}],excluded=[{'source':'unknown','reason':'not mapped'}]);return p
    def test_same_dataset_two_renderers(self):
        b,s=compile_plan(self.view,self.p);g,t=compile_plan(self.view,self.studio(),anchor=self.anchor)
        self.assertEqual(b['dataset_sha256'],g['dataset_sha256']);self.assertNotEqual(b['preset_sha256'],g['preset_sha256'])
        out=d.preview(s,expected_sha256=d.digest(s));self.assertIsNone(out['state']);self.assertEqual(out['mapped'],{'bar:1':10,'bar:2':None});self.assertTrue(out['svg'].startswith(b'<?xml'))
        out=d.plan(t,expected_sha256=d.digest(t));self.assertEqual(out['input']['nuclei'][0]['observed'],5);self.assertEqual(out['input']['nuclei'][0]['cycles'],2);self.assertEqual(out['input']['nuclei'][1:],self.anchor['input']['nuclei'][1:])
    def test_missing_not_zero(self):
        r,s=compile_plan(self.view,self.p);self.assertIsNone(r['resolved'][1]['mapped']);v=deepcopy(self.view);v['metrics'][2].update(value=0,quality='MANUAL_SYNTHETIC');r,s=compile_plan(v,self.p);self.assertEqual(r['resolved'][1]['mapped'],0)
    def test_hold(self):
        p=deepcopy(self.p);p['rules'][1]['missing']='HOLD';r,s=compile_plan(self.view,p);self.assertEqual(r['status'],'HOLD');self.assertIsNone(s);self.assertIsNone(r['session_sha256'])
    def test_studio_missing_hold(self):
        p=self.studio();p['rules'][0]['source']='unknown';p['excluded']=[{'source':'activity','reason':'not mapped'}];r,s=compile_plan(self.view,p,anchor=self.anchor);self.assertEqual(r['hold_targets'],['nucleus:0:observed']);self.assertIsNone(s)
    def test_studio_null_rejected(self):
        p=self.studio();p['rules'][0]['missing']='PROPAGATE_NULL';self.assertRaises(ValueError,compile_plan,self.view,p,anchor=self.anchor)
    def test_units(self):
        self.p['rules'][0]['unit']='events';self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_missing_exclusion(self):
        self.p['excluded']=[];self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_duplicate_target(self):
        self.p['rules'][1]['target']='bar:1';self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_unknown_target(self):
        self.p['rules'][0]['target']='bar:5';self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_gain_budget(self):
        self.view['metrics'][0]['value']=10**9;self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_invalid_studio_input(self):
        p=self.studio();p['rules'][1]['gain']=3;self.assertRaises(ValueError,compile_plan,self.view,p,anchor=self.anchor)
    def test_anchor_required(self):
        self.assertRaises(ValueError,compile_plan,self.view,self.studio());self.assertRaises(ValueError,compile_plan,self.view,self.p,anchor=self.anchor)
    def test_reject_chronicle(self):
        v=deepcopy(self.view);v['source'].update(type='chronicle-snapshot',receipt='a'*64,selection='all-exported');v['metrics'][0]['quality']='OBSERVED_EXPORT_COUNT';v['metrics'][1]['quality']='OBSERVED_EXPORT_COUNT';v['metrics'][2]['quality']='UNKNOWN_REAL_COUNT';self.assertRaises(ValueError,compile_plan,v,self.p)
    def test_verify_reproduction(self):
        r,s=compile_plan(self.view,self.p);h=c.sha(c.canonical(r));self.assertEqual(verify_plan(r,trusted_plan_sha256=h,dataset=self.view,preset=self.p),s);self.p['revision']=2;self.assertRaises(ValueError,verify_plan,r,trusted_plan_sha256=h,dataset=self.view,preset=self.p)
    def test_resealed_report_tamper(self):
        r,s=compile_plan(self.view,self.p);r['resolved'][0]['mapped']=999;self.assertRaises(ValueError,verify_plan,r,trusted_plan_sha256=c.sha(c.canonical(r)),dataset=self.view,preset=self.p)
    def test_no_alias_or_mutation(self):
        before=deepcopy((self.view,self.p,self.anchor));r,s=compile_plan(self.view,self.studio(),anchor=self.anchor);r['source']['instance']='changed';self.assertEqual((self.view,self.p,self.anchor),before)
    def test_explicit_revision_identity(self):
        r,s=compile_plan(self.view,self.p);self.p['revision']=2;q,t=compile_plan(self.view,self.p);self.assertEqual(s,t);self.assertNotEqual(r['preset_sha256'],q['preset_sha256'])
    def test_rule_gain_bool(self):
        self.p['rules'][0]['gain']=True;self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_exclusion_overlap(self):
        self.p['excluded'].append({'source':'activity','reason':'conflicting'});self.assertRaises(ValueError,compile_plan,self.view,self.p)
    def test_provenance_instance_distinct(self):
        r,s=compile_plan(self.view,self.p);self.view['source']['instance']='other';q,t=compile_plan(self.view,self.p);self.assertEqual(s,t);self.assertNotEqual(r['dataset_sha256'],q['dataset_sha256'])
