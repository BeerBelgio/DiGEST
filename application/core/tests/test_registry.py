import unittest,sys,tempfile,json,copy,threading,urllib.request,urllib.error,hashlib,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playground import Lab,Server,fixture,pack
from renderer_registry import render,metric_fixture,REGISTRY
from contract import digest,read_bundle
class RegistryTest(unittest.TestCase):
 def test_stateless(self):
  d=metric_fixture();a=render('signal-bars',d);self.assertIsNone(a.state);self.assertIsNone(a.checkpoint);self.assertIn(b'gamma: unavailable',a.svg)
  d['metrics'].reverse();self.assertEqual(a.svg,render('signal-bars',d).svg)
  d['metrics'][1]['value']=0;self.assertNotEqual(a.svg,render('signal-bars',d).svg)
  with self.assertRaises(ValueError):render('signal-bars',d,{})
 def test_invalid(self):
  for v in (-1,True,'0',float('nan')):
   d=metric_fixture();d['metrics'][0]['value']=v
   with self.assertRaises(ValueError):render('signal-bars',d)
  d=metric_fixture();d['metrics'].append(d['metrics'][0]);self.assertRaises(ValueError,render,'signal-bars',d)
  self.assertRaises(ValueError,render,'unknown',{})
  self.assertRaises(ValueError,render,'signal-bars',fixture('initial'))
 def test_two_renderers_http_and_session_transfer(self):
  with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
   source=Lab(a);target=Lab(b);adv=fixture('advance');p=source.action('preview',{'revision':0,'input':adv});source.action('apply',{'revision':0,'input':adv,'candidate_sha256':p['bundle_sha256']});s=Server(target);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
   try:
    def req(path,body=None):
     headers={'X-Studio37-Token':s.token,'Origin':s.origin,'Content-Type':'application/json'}
     try:
      with urllib.request.urlopen(urllib.request.Request(s.origin+'/api/'+path,data=None if body is None else json.dumps(body).encode(),headers=headers),timeout=40) as r:return r.status,r.read()
     except urllib.error.HTTPError as e:return e.code,e.read()
    original=target.current.read_bytes();mtime=target.current.stat().st_mtime_ns
    self.assertEqual(len(json.loads(req('renderers')[1])),2);status,raw=req('probe/render',{'input':metric_fixture()});self.assertEqual(status,200);v=json.loads(raw);self.assertIsNone(v['state']);self.assertEqual(digest(base64.b64decode(v['svg'])),v['sha256']);self.assertEqual(original,target.current.read_bytes());self.assertEqual(mtime,target.current.stat().st_mtime_ns)
    self.assertEqual(req('probe/render',{'input':{}})[0],400)
    self.assertEqual(req('import-session',{'revision':0,'json':'{}'})[0],400);self.assertEqual(original,target.current.read_bytes())
    session=source.current.read_text();self.assertEqual(req('import-session',{'revision':0,'json':session})[0],200);self.assertEqual(source.current.read_bytes(),target.current.read_bytes());self.assertEqual(req('export/session')[1],source.current.read_bytes())
    self.assertEqual(req('import-session',{'revision':0,'json':session})[0],409)
    self.assertEqual(req('import-session',{'revision':1,'json':session})[0],200)
    self.assertEqual(target.rev,1);self.assertEqual(target.bundle,source.bundle)
   finally:s.shutdown();s.server_close();t.join()
if __name__=='__main__':unittest.main(verbosity=2)
