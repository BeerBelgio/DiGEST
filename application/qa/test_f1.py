import base64, copy, hashlib, http.client, json, threading, unittest
from unittest.mock import patch
import f1_server as f
import digest_session as d
import e2b_mapping as e
import digest_stateful_binding as sb

class F1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=f.Server();cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def request(self,path,payload=None,*,raw=None,headers=None):
        s=self.server;h={'Host':s.host,'Origin':s.origin,'X-DiGEST-Token':s.token,'Content-Type':'application/json'};h.update(headers or {});con=http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=20)
        try:
            con.request('GET' if payload is None and raw is None else 'POST',path,body=raw if raw is not None else (json.dumps(payload) if payload is not None else None),headers=h);r=con.getresponse();b=r.read();return r.status,json.loads(b) if r.getheader('Content-Type').startswith('application/json') else b
        finally:con.close()
    def pair(self,r='signal-bars'):
        x=f.demo(r);return {k:x[k] for k in ('dataset','preset')}
    def test_catalog(self):
        code,x=self.request('/api/catalog');self.assertEqual(code,200);self.assertEqual([r['name'] for r in x['renderers']],['Signal Bars','Spatophillium','WildFlowers']);self.assertFalse(x['renderers'][2]['available'])
    def test_exact_bars_preview(self):
        pair=self.pair();plan,session=e.compile_plan(**pair);expected=d.preview(session,expected_sha256=d.digest(session));code,x=self.request('/api/preview',pair);self.assertEqual(code,200);self.assertEqual(x['plan'],plan);self.assertEqual(base64.b64decode(x['preview']['svg']),expected['svg']);self.assertEqual(x['preview']['receipt'],expected['receipt']);self.assertIsNone(x['preview']['state'])
    def test_studio_plan_anchor_no_render(self):
        pair=self.pair('studio37');expected,_=e.compile_plan(**pair,anchor=sb.template()['anchor']);with_patch=patch.object(d,'preview',side_effect=AssertionError('unexpected render'))
        with with_patch:code,x=self.request('/api/plan',pair)
        self.assertEqual(code,200);self.assertEqual(x['plan'],expected);self.assertIsNone(x['preview'])
    def test_missing_studio_hold(self):
        pair=self.pair('studio37');pair['dataset']['metrics'][0].update(value=None,quality='MANUAL_MISSING');code,x=self.request('/api/preview',pair);self.assertEqual(code,200);self.assertEqual(x['plan']['status'],'HOLD');self.assertIsNone(x['preview'])
    def test_missing_bars_not_zero(self):
        pair=self.pair();pair['dataset']['metrics'][0].update(value=None,quality='MANUAL_MISSING');code,x=self.request('/api/preview',pair);self.assertEqual(code,200);self.assertIn(b'N/A',base64.b64decode(x['preview']['svg']));self.assertIsNone(x['plan']['resolved'][0]['mapped'])
    def test_invalid_unit_and_implicit_exclusion(self):
        pair=self.pair();pair['preset']['rules'][0]['unit']='seconds';self.assertEqual(self.request('/api/plan',pair)[0],400);pair=self.pair();pair['preset']['rules'].pop();self.assertEqual(self.request('/api/plan',pair)[0],400)
    def test_explicit_exclusion(self):
        pair=self.pair();r=pair['preset']['rules'].pop();pair['preset']['excluded'].append({'source':r['source'],'reason':'not used in this draft'});self.assertEqual(self.request('/api/plan',pair)[0],200)
    def test_duplicate_and_nonfinite(self):
        for raw in ('{"dataset":{},"dataset":{},"preset":{}}','{"dataset":NaN,"preset":{}}'):self.assertEqual(self.request('/api/plan',raw=raw)[0],400)
    def test_import(self):
        pair=self.pair();raw=json.dumps(pair['dataset']);code,x=self.request('/api/import',{'part':'dataset','raw':raw,'other':pair['preset']});self.assertEqual(code,200);self.assertEqual(x['imported'],pair['dataset']);self.assertEqual(self.request('/api/import',{'part':'dataset','raw':'{"schema":1,"schema":2}','other':pair['preset']})[0],400)
    def test_wrong_host_origin_token(self):
        for h in ({'Host':'evil.test'},{'Origin':'http://evil.test'},{'X-DiGEST-Token':'wrong'}):self.assertEqual(self.request('/api/preview',self.pair(),headers=h)[0],403)
    def test_no_write_or_arbitrary_path(self):
        self.assertEqual(self.request('/api/commit',self.pair())[0],404);self.assertEqual(self.request('/../digest_session.py')[0],404);self.assertEqual(self.request('/api/demo/wildflowers')[0],404)
    def test_invalid_renderer(self):
        pair=self.pair();pair['preset']['renderer']='wildflowers';self.assertEqual(self.request('/api/preview',pair)[0],400)
    def test_plan_stateless_no_render(self):
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):code,x=self.request('/api/plan',self.pair())
        self.assertEqual(code,200);self.assertIsNone(x['preview'])
    def test_body_budget(self):self.assertEqual(self.request('/api/preview',raw=' '* (f.MAX_BODY+1))[0],400)
    def test_synthetic_guard(self):
        p=self.pair();p['dataset']['source']['type']='chronicle-snapshot';self.assertEqual(self.request('/api/plan',p)[0],400)
