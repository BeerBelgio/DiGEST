import unittest,tempfile,threading,urllib.request,urllib.error,json,base64,copy
from pathlib import Path
from playground import Lab,Server
import mapping_lab as m
class Mapping(unittest.TestCase):
 def test_clone_rewind(self):
  s=m.demo();a=m.preview(s);self.assertEqual(a['svg'],m.live_anchor().svg);s['timeline']['tick']=50;b=m.preview(s);self.assertNotEqual(a['svg'],b['svg']);s['timeline']['tick']=0;self.assertEqual(m.preview(s)['svg'],a['svg']);s['timeline']['tick']=50;self.assertEqual(m.preview(s)['svg'],b['svg'])
 def test_shared_dataset(self):
  s=m.demo();s['timeline']['tick']=10;v=m.preview(s);s['preset']=m.bar_preset();b=m.preview(s);self.assertEqual(v['values'],b['values']);self.assertIsNone(b['state']);self.assertIsNone(b['mapped']['bar:4']);self.assertIn(b'Unavailable',b['svg']);s['dataset']['metrics'][0]['label']='<script>& renamed';c=m.preview(s);self.assertIn(b'&lt;script&gt;&amp; renamed',c['svg']);self.assertNotIn(b'<script>',c['svg']);self.assertEqual(b['mapped'],c['mapped'])
 def test_multi_mapping(self):
  s=m.demo();s['preset']=m.bar_preset();s['preset']['rules'].append({'source':'commits','target':'bar:1','gain':2,'curve':'linear'});self.assertEqual(m.resolve(s)[1]['bar:1'],22);s['preset']['rules'].reverse();self.assertEqual(m.resolve(s)[1]['bar:1'],22)
 def test_invalid(self):
  for f in (lambda s:s['timeline'].update(tick=-1),lambda s:s['timeline'].update(tick=1000001),lambda s:s['dataset']['metrics'][0].update(value=True),lambda s:s['preset']['rules'][0].update(target='invalid'),lambda s:s['preset']['rules'].append(s['preset']['rules'][0]),lambda s:s['dataset']['metrics'][0].update(value=None,quality='missing')):
   s=m.demo();f(s)
   with self.assertRaises(ValueError):m.preview(s)
 def test_http_and_live_isolation(self):
  with tempfile.TemporaryDirectory() as d:
   lab=Lab(d);before=lab.current.read_bytes();mtime=lab.current.stat().st_mtime_ns;server=Server(lab);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
   try:
    def req(path,data=None,auth=True):
     h={'Origin':server.origin,'Content-Type':'application/json'}
     if auth:h['X-Studio37-Token']=server.token
     try:
      with urllib.request.urlopen(urllib.request.Request(server.origin+path,data=None if data is None else json.dumps(data).encode(),headers=h),timeout=45) as r:return r.status,r.read()
     except urllib.error.HTTPError as e:return e.code,e.read()
    self.assertEqual(req('/mapping')[0],200);self.assertEqual(req('/mapping.js')[0],200);self.assertEqual(req('/api/mapping/live',auth=False)[0],403);live=req('/api/mapping/live')[1];s=m.demo();s['timeline']['tick']=8
    self.assertEqual(req('/api/mapping/preview',{'session':s},False)[0],403);self.assertEqual(req('/api/mapping/preview',{'session':s})[0],200);self.assertEqual(req('/api/mapping/preview',{'session':{}})[0],400);self.assertEqual(req('/api/mapping/live')[1],live);self.assertEqual(lab.current.read_bytes(),before);self.assertEqual(lab.current.stat().st_mtime_ns,mtime);self.assertEqual(lab.rev,0)
   finally:server.shutdown();server.server_close();t.join()
if __name__=='__main__':unittest.main()
