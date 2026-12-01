"""F3 read-only transport tests; Studio37 uses F2's declared double offline."""
import base64, json, http.client, os, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
import digest_session as d
import digest_store as s
import f3_server as f
from test_f2 import req,args,pair,edited,preview,stop_server

def live_req(server,op,payload,headers=None):
    h={'Host':server.host,'Origin':server.origin,'X-DiGEST-Token':server.token,'Content-Type':'application/json'};h.update(headers or {});con=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=120)
    try:
        con.request('POST','/api/live/'+op,body=json.dumps(payload),headers=h);r=con.getresponse();return r.status,json.loads(r.read())
    finally:con.close()

def inventory(root):
    return {p.relative_to(root).as_posix():('dir' if p.is_dir() else d.digest(p.read_bytes())) for p in root.rglob('*') if not p.is_symlink()}

class F3(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.start();self.addCleanup(self.stop);self.mock=patch.object(d,'preview',side_effect=preview);self.render=self.mock.start();self.addCleanup(self.mock.stop)
    def start(self):
        self.server=f.Server(self.root);self.th=threading.Thread(target=self.server.serve_forever,daemon=True);self.th.start()
    def stop(self):
        if self.server:stop_server(self.server,self.th);self.server=None
    def call(self,op,p,code=200):
        n,x=req(self.server,op,p);self.assertEqual(n,code,str(x)[:300]);return x
    def live(self,op,p,code=200):
        n,x=live_req(self.server,op,p);self.assertEqual(n,code,str(x)[:300]);return x
    def create(self,name='a',renderer='signal-bars'):return self.call('create',{'name':name,**pair(renderer)})
    def stage(self,w,p=None,code=200):
        x=self.call('preview',args(w)|(p or {k:w[k] for k in ('dataset','preset')})|{'interpret_correction':False},code);w['status']=x['status'];return x
    def confirm(self,w,p,code=200):return self.call('confirm',args(w)|{k:p['preview'][k] for k in ('preview_id','receipt_sha256')},code)
    def commit(self,w,p=None):return self.confirm(w,self.stage(w,p))
    def read(self,w,scope=None):
        before=inventory(self.root);n=self.render.call_count;lib=self.server.library;active,handle,pending,initial=lib.active,lib.handle,lib.pending,lib.initial;state=None if active is None else active.status()
        x=self.live('read',{'name':w['name']});self.assertEqual(x['svg'],w['confirmed']['svg']);self.assertEqual(x['revision'],w['status']['live_revision']);self.assertEqual(x['work_id'],w['status']['work_id']);self.assertEqual(x['archive_sha256'],w['status']['archive_sha256']);self.assertEqual(x['svg_sha256'],w['confirmed']['receipt']['svg_sha256']);self.assertEqual(x['state_sha256'],w['confirmed']['receipt']['state_sha256']);self.assertEqual(d.digest(base64.b64decode(x['svg'],validate=True)),x['svg_sha256']);self.assertFalse(x['publication_authorized']);self.assertEqual(inventory(self.root),before);self.assertEqual(self.render.call_count,n);self.assertIs(lib.active,active);self.assertEqual((lib.handle,lib.pending,lib.initial),(handle,pending,initial));self.assertEqual(None if active is None else active.status(),state)
        if scope:self.assertEqual(x['scope'],scope)
        return x
    def test_empty_and_unconfirmed_hidden(self):
        self.assertEqual(self.live('list',{})['works'],[]);w=self.create();self.stage(w);before=inventory(self.root);self.assertEqual(self.live('list',{})['works'],[]);self.live('read',{'name':'a'},404);self.assertEqual(inventory(self.root),before)
    def test_pending_draft_isolated_bars(self):
        w=self.commit(self.create());old=self.read(w,'LAST_LOCAL_ACKNOWLEDGED');p=self.stage(w,edited(w,30));self.assertEqual(self.read(w),old);n=self.render.call_count;z=self.confirm(w,p);self.assertEqual(n,self.render.call_count);new=self.read(z);self.assertEqual(new['revision'],2);self.assertNotEqual(new['svg_sha256'],old['svg_sha256'])
    def test_pending_draft_isolated_studio(self):
        w=self.commit(self.create(renderer='studio37'));old=self.read(w);p=self.stage(w,edited(w,22));self.assertEqual(old,self.read(w));z=self.confirm(w,p);self.assertNotEqual(self.read(z)['state_sha256'],old['state_sha256'])
    def test_missing_hold_preserves_live(self):
        w=self.commit(self.create(renderer='studio37'));old=self.read(w);self.assertEqual(self.stage(w,edited(w,None))['plan']['status'],'HOLD');self.assertEqual(self.read(w),old)
    def test_close_restart_without_lock_creation(self):
        w=self.commit(self.create());self.call('close',args(w));(self.root/'a'/'live.lock').unlink();before=inventory(self.root);self.read(w,'VERIFIED_ON_DISK');self.stop();self.start();self.read(w,'VERIFIED_ON_DISK');self.assertEqual(inventory(self.root),before);self.assertIsNone(self.server.library.active)
    def test_independent_selection_while_active(self):
        a=self.commit(self.create('a'));self.call('close',args(a));b=self.commit(self.create('b'));p=self.stage(b,edited(b,33));self.assertEqual([x['name'] for x in self.live('list',{})['works']],['a','b']);self.read(a,'VERIFIED_ON_DISK');self.read(b,'LAST_LOCAL_ACKNOWLEDGED');self.confirm(b,p)
    def test_uncertain_replace_hold_then_reconcile(self):
        w=self.commit(self.create());p=self.stage(w,edited(w,30));n=self.render.call_count
        with patch.object(self.server.library.active._store,'_sync_directory',side_effect=OSError('injected')):self.confirm(w,p,503)
        before=inventory(self.root);self.live('read',{'name':'a'},409);self.assertEqual(inventory(self.root),before);z=self.call('reconcile',{'handle':w['handle']})['work'];self.read(z);self.assertEqual(n,self.render.call_count)
    def test_active_disk_mismatch(self):
        w=self.commit(self.create());path=self.root/'a'/'live.json';path.write_bytes(b'{}');self.live('read',{'name':'a'},409);self.assertEqual(path.read_bytes(),b'{}')
    def test_inactive_corruption_rejected(self):
        w=self.commit(self.create());self.call('close',args(w));path=self.root/'a'/'live.json';path.write_bytes(b'{}');self.live('read',{'name':'a'},400);self.assertEqual(path.read_bytes(),b'{}')
    def test_path_guard_and_unsupported_schema(self):
        for name in ('../escape','/tmp/evil','Bad','a/b','a.b'):self.live('read',{'name':name},400)
        (self.root/'link').symlink_to(self.root,target_is_directory=True);self.live('read',{'name':'link'},400)
        (self.root/'symlink').mkdir();(self.root/'symlink'/'live.json').symlink_to('/dev/null');self.live('read',{'name':'symlink'},503)
        (self.root/'fifo').mkdir();os.mkfifo(self.root/'fifo'/'live.json');self.live('read',{'name':'fifo'},400)
        folder=self.root/'old';folder.mkdir();w=f.f2.DurableWork.create_genesis(folder);import e2b_mapping as e
        p=pair();_,session=e.compile_plan(p['dataset'],p['preset']);w.stage(session,expected_sha256=d.digest(session),**f.f2.revisions(w));x=w.preview(**f.f2.revisions(w));w.confirm(**w.review(preview_id=x['preview_id'],receipt_sha256=x['receipt_sha256'],**f.f2.revisions(w)));self.live('read',{'name':'old'},400)
    def test_authorization_and_no_live_mutation_routes(self):
        for h in ({'Host':'evil.test'},{'Origin':'http://evil.test'},{'X-DiGEST-Token':'wrong'}):self.assertEqual(live_req(self.server,'list',{},h)[0],403)
        for op in ('confirm','create','delete','reconcile','preview'):self.live(op,{},404)
        self.live('list',{'extra':1},400);self.assertEqual(list(self.root.iterdir()),[])
    def test_live_and_original_ui_assets(self):
        for path,needle in [('/',b'href="/live" target="_blank"'),('/live',b'live-export'),('/live.js',b'crypto.subtle.digest'),('/app.js',b'api/library/confirm'),('/style.css',b'.library')]:
            c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
            try:
                c.request('GET',path,headers={'Host':self.server.host});r=c.getresponse();raw=r.read();self.assertEqual(r.status,200);self.assertIn(needle,raw);self.assertEqual(r.getheader('Cache-Control'),'no-store')
            finally:c.close()
        self.assertEqual(list(self.root.iterdir()),[])
