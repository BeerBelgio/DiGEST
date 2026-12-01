import unittest,tempfile,sys,threading,json,urllib.request,urllib.error,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playground import Lab,Server,fixture,unpack
from contract import digest,read_bundle
class PlaygroundTest(unittest.TestCase):
 def test_workflow(self):
  with tempfile.TemporaryDirectory() as td:
   lab=Lab(td);initial=lab.current.read_bytes();initial_bundle=lab.bundle;stamp=lab.current.stat().st_mtime_ns
   self.assertEqual(digest(read_bundle(initial_bundle)[0]),'3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666')
   adv=fixture('advance');p=lab.action('preview',{'revision':0,'input':adv})
   self.assertEqual(lab.current.read_bytes(),initial);self.assertEqual(lab.current.stat().st_mtime_ns,stamp)
   self.assertEqual(p['report']['public_candidate_svg_sha256'],'447355059b1862db614829b5a74b6d95dcd5dcb6637a8d21412ac73e19b50220')
   with self.assertRaises(ValueError):lab.action('apply',{'revision':0,'input':adv,'candidate_sha256':'wrong'})
   v=lab.action('apply',{'revision':0,'input':adv,'candidate_sha256':p['bundle_sha256']});self.assertTrue(v['changed']);self.assertEqual(v['revision'],1)
   advanced=lab.current.read_bytes();stamp=lab.current.stat().st_mtime_ns
   self.assertFalse(lab.action('replay',{'revision':1})['changed']);self.assertEqual(lab.current.stat().st_mtime_ns,stamp)
   self.assertFalse(lab.action('apply',{'revision':1,'input':adv,'candidate_sha256':p['bundle_sha256']})['changed'])
   self.assertEqual(lab.current.stat().st_mtime_ns,stamp)
   with self.assertRaises(ValueError):lab.action('reset',{'revision':0})
   bad=copy.deepcopy(adv);bad['nuclei'][0]['cycles']=999
   with self.assertRaises(ValueError):lab.action('preview',{'revision':1,'input':bad})
   self.assertEqual(lab.current.read_bytes(),advanced)
   lab.action('save',{'revision':1});saved=lab.saved.read_bytes();self.assertEqual(saved,advanced)
   reg=lab.action('preview',{'revision':1,'input':fixture('regression')});self.assertEqual(reg['report']['public_candidate_svg_sha256'],p['report']['public_candidate_svg_sha256']);self.assertEqual(reg['state']['projects']['lab-nucleus-01']['maturity'],1)
   lab.action('apply',{'revision':1,'input':fixture('regression'),'candidate_sha256':reg['bundle_sha256']})
   lab.action('reset',{'revision':2});self.assertEqual(lab.current.read_bytes(),initial);self.assertEqual(lab.saved.read_bytes(),saved)
   lab.action('restore',{'revision':3});self.assertEqual(lab.current.read_bytes(),advanced)
   new=Lab(td);self.assertEqual(new.current.read_bytes(),advanced);self.assertEqual(new.bundle,lab.bundle)
   new.saved.write_bytes(b'corrupted');before=new.current.read_bytes()
   with self.assertRaises(ValueError):new.action('restore',{'revision':0})
   self.assertEqual(new.current.read_bytes(),before)
   new.current.write_bytes(b'corrupt')
   with self.assertRaises(ValueError):Lab(td)
   self.assertEqual(new.current.read_bytes(),b'corrupt')
 def test_http(self):
  with tempfile.TemporaryDirectory() as td:
   lab=Lab(td);s=Server(lab);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
   try:
    def req(path,body=None,token=True,origin=None):
     h={}
     if token:h['X-Studio37-Token']=s.token
     if body is not None:h.update({'Content-Type':'application/json','Origin':origin or s.origin})
     try:
      with urllib.request.urlopen(urllib.request.Request(s.origin+path,data=json.dumps(body).encode() if body is not None else None,headers=h),timeout=30) as r:return r.status,r.read()
     except urllib.error.HTTPError as e:return e.code,e.read()
    self.assertEqual(s.server_address[0],'127.0.0.1');self.assertEqual(req('/')[0],200);self.assertEqual(req('/api/current',token=False)[0],403)
    self.assertEqual(req('/api/reset',{'revision':0},origin='http://example.org')[0],403);self.assertEqual(req('/api/reset',{'revision':0},token=False)[0],403)
    self.assertEqual(req('/api/reset',{'revision':999})[0],409);self.assertEqual(req('/api/preview',{'revision':0,'input':{}})[0],400)
    self.assertEqual(req('/api/export/svg')[1],read_bundle(lab.bundle)[0]);self.assertEqual(req('/api/export/bundle')[1],lab.bundle)
    self.assertEqual(req('/api/export/input')[0],200);self.assertEqual(req('/api/fixture/invalid')[0],400)
    initial=lab.current.read_bytes();status,raw=req('/api/fixture/advance');self.assertEqual(status,200);adv=json.loads(raw)
    self.assertEqual(req('/api/validate-input',{'revision':0,'json':json.dumps(adv)})[0],200)
    self.assertEqual(req('/api/validate-input',{'revision':0,'json':'{\"schema\":1,\"schema\":2}'})[0],400)
    self.assertEqual(req('/api/validate-input',{'revision':0,'json':'{}'})[0],400)
    self.assertEqual(req('/api/validate-input',{'revision':0,'json':' '*32769})[0],400)
    self.assertEqual(req('/api/validate-input',{'revision':999,'json':json.dumps(adv)})[0],409)
    self.assertEqual(lab.current.read_bytes(),initial)
    self.assertEqual(lab.rev,0)
    status,raw=req('/api/preview',{'revision':0,'input':adv});self.assertEqual(status,200);p=json.loads(raw);self.assertEqual(lab.current.read_bytes(),initial)
    self.assertEqual(req('/api/apply',{'revision':0,'input':adv,'candidate_sha256':'bad'})[0],409)
    status,raw=req('/api/apply',{'revision':0,'input':adv,'candidate_sha256':p['bundle_sha256']});self.assertEqual(status,200);self.assertTrue(json.loads(raw)['changed']);advanced=lab.current.read_bytes()
    self.assertEqual(req('/api/save',{'revision':1})[0],200);self.assertEqual(req('/api/reset',{'revision':1})[0],200);self.assertEqual(lab.current.read_bytes(),initial)
    self.assertEqual(req('/api/restore',{'revision':2})[0],200);self.assertEqual(lab.current.read_bytes(),advanced)
    self.assertEqual(req('/api/replay',{'revision':3})[0],200);self.assertEqual(lab.current.read_bytes(),advanced)
    self.assertEqual(digest(req('/api/export/svg')[1]),'447355059b1862db614829b5a74b6d95dcd5dcb6637a8d21412ac73e19b50220')
   finally:s.shutdown();s.server_close();t.join()
if __name__=='__main__':unittest.main(verbosity=2)
