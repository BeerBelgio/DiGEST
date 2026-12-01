"""HTTP workflow tests. Offline Studio37 uses named D/E transport double, never artwork."""
import base64, copy, http.client, json, os, subprocess, sys, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_mapping_binding as m
import f2_server as f
from test_e2a_binding import transport_double
REAL=d.preview

def preview(data,*,expected_sha256):
    if d.load(data,expected_sha256=expected_sha256)['engine']['renderer']=='studio37':return transport_double(data,expected_sha256=expected_sha256)
    return REAL(data,expected_sha256=expected_sha256)

def req(server,op,payload,headers=None):
    h={'Host':server.host,'Origin':server.origin,'X-DiGEST-Token':server.token,'Content-Type':'application/json'};h.update(headers or {});con=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=120)
    try:
        con.request('POST','/api/library/'+op,body=json.dumps(payload),headers=h);r=con.getresponse();return r.status,json.loads(r.read())
    finally:con.close()

def args(w):return {'handle':w['handle'],**{k:w['status'][k] for k in ('live_revision','draft_revision')}}
def pair(renderer='signal-bars'):
    x=f.f.demo(renderer);return {k:x[k] for k in ('dataset','preset')}
def edited(w,n):
    p=copy.deepcopy({k:w[k] for k in ('dataset','preset')});p['dataset']['metrics'][0].update(value=n,quality='MANUAL_MISSING' if n is None else 'MANUAL_SYNTHETIC');return p

def run_server(root):
    srv=f.Server(root);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();return srv,th

def stop_server(srv,th):srv.shutdown();srv.server_close();th.join()

class F2(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.server,self.th=run_server(self.root);self.addCleanup(self.stop);self.mock=patch.object(d,'preview',side_effect=preview);self.render=self.mock.start();self.addCleanup(self.mock.stop)
    def stop(self):
        if self.server:stop_server(self.server,self.th);self.server=None
    def call(self,op,p,code=200):
        status,x=req(self.server,op,p);self.assertEqual(status,code,str(x)[:500]);return x
    def create(self,name='a',renderer='signal-bars'):return self.call('create',{'name':name,**pair(renderer)})
    def stage(self,w,p=None,correction=False,code=200):
        x=self.call('preview',args(w)| (p or {k:w[k] for k in ('dataset','preset')}) | {'interpret_correction':correction},code);w['status']=x['status'];return x
    def approve(self,w,p,code=200):return self.call('confirm',args(w)|{k:p['preview'][k] for k in ('preview_id','receipt_sha256')},code)
    def commit(self,w,p=None,correction=False):
        x=self.stage(w,p,correction);n=self.render.call_count;out=self.approve(w,x);self.assertEqual(n,self.render.call_count);self.assertEqual(out['confirmed']['svg'],x['preview']['svg']);self.assertEqual(out['confirmed']['receipt_sha256'],x['preview']['receipt_sha256']);return out
    def raw(self,name='a'):return (self.root/name/'live.json').read_bytes()
    def test_exact_confirm_and_reopen(self):
        w=self.create();self.assertFalse((self.root/'a'/'live.json').exists());p=self.stage(w);self.assertFalse((self.root/'a'/'live.json').exists());x=self.approve(w,p);self.assertEqual(self.render.call_count,1);self.assertEqual(x['confirmed']['svg'],p['preview']['svg']);raw=self.raw();self.call('close',args(x));self.stop();self.server,self.th=run_server(self.root);y=self.call('open',{'name':'a'});self.assertEqual(y['confirmed'],x['confirmed']);self.assertEqual(self.raw(),raw);self.assertEqual(self.render.call_count,1);z=self.commit(y,edited(y,24));self.assertEqual(z['status']['live_revision'],2);self.assertEqual(s.parse(self.raw())[1]['revision'],1)
    def test_studio_memory_and_correction(self):
        w=self.commit(self.create(renderer='studio37'));w=self.commit(w,edited(w,22));raw=self.raw();self.stage(w,edited(w,5),code=400);self.assertEqual(self.raw(),raw);y=self.commit(w,edited(w,5),True);self.assertEqual(y['confirmed']['state']['projects']['lab-nucleus-00']['evidence_peak'],22);self.assertEqual(y['confirmed']['binding']['interpretation'],'EXPLICIT_CORRECTION')
    def test_stale_preview_and_revision(self):
        w=self.create();old=self.stage(w);oldargs=args(w);new=self.stage(w,edited(w,20));self.call('confirm',oldargs|{k:old['preview'][k] for k in ('preview_id','receipt_sha256')},400);self.approve(w,old,400);self.assertFalse((self.root/'a'/'live.json').exists());x=self.approve(w,new);self.assertEqual(x['status']['live_revision'],1)
    def test_bad_receipt(self):
        w=self.create();p=self.stage(w);self.call('confirm',args(w)|{'preview_id':p['preview']['preview_id'],'receipt_sha256':'0'*64},400);self.assertFalse((self.root/'a'/'live.json').exists())
    def test_missing_hold_invalidates_candidate(self):
        w=self.create(renderer='studio37');p=self.stage(w);z=self.stage(w,edited(w,None));self.assertEqual(z['plan']['status'],'HOLD');self.assertIsNone(z['preview']);self.approve(w,p,400);self.assertFalse((self.root/'a'/'live.json').exists())
    def test_plan_no_render_invalidates_candidate(self):
        w=self.create();p=self.stage(w);n=self.render.call_count;z=self.call('plan',args(w)|edited(w,15)|{'interpret_correction':False});self.assertEqual(n,self.render.call_count);self.assertEqual(z['plan']['status'],'READY');self.approve(w,p,400)
    def test_pin_after_confirm(self):
        w=self.commit(self.create());raw=self.raw();p=edited(w,18);p['preset']['rules'][0]['gain']=2;self.stage(w,p,code=400);p=edited(w,18);p['dataset']['source']['instance']='other';self.stage(w,p,code=400);self.assertEqual(self.raw(),raw)
    def test_close_discards_draft(self):
        w=self.commit(self.create());raw=self.raw();self.stage(w,edited(w,19));self.call('close',args(w));y=self.call('open',{'name':'a'});self.assertEqual(y['dataset'],w['dataset']);self.assertEqual(self.raw(),raw);self.assertEqual(y['status']['live_revision'],1)
    def test_duplicate_and_abandoned(self):
        w=self.create();self.call('close',args(w));self.assertEqual(self.call('list',{})['works'],[{'name':'a','status':'UNCONFIRMED_OR_UNAVAILABLE'}]);self.call('open',{'name':'a'},400);self.call('create',{'name':'a',**pair()},400);self.assertFalse((self.root/'a'/'live.json').exists())
    def test_path_guard(self):
        for name in ('../escape','/tmp/evil','Bad','a/b','a.b'):self.call('create',{'name':name,**pair()},400)
        (self.root/'link').symlink_to(self.root,target_is_directory=True);self.call('create',{'name':'link',**pair()},400);self.call('open',{'name':'link'},400)
    def test_auth(self):
        for h in ({'Host':'evil.test'},{'Origin':'http://evil.test'},{'X-DiGEST-Token':'wrong'}):self.assertEqual(req(self.server,'create',{'name':'a',**pair()},h)[0],403)
        self.assertEqual(list(self.root.iterdir()),[])
    def test_stale_handle_resume(self):
        w=self.create();p=self.stage(w);x=self.call('resume',{});self.assertNotEqual(w['handle'],x['handle']);self.approve(w,p,400);self.approve(x,p,400);self.commit(x)
    def test_pre_replace_reconcile(self):
        w=self.commit(self.create());raw=self.raw();p=self.stage(w,edited(w,30))
        with patch.object(s.os,'replace',side_effect=OSError('injected')):x=self.approve(w,p,503)
        self.assertTrue(x['status']['reconciliation_required']);w['status']=x['status'];self.call('close',args(w),400);y=self.call('reconcile',{'handle':w['handle']});self.assertEqual(y['outcome'],'NOT_COMMITTED');self.assertEqual(self.raw(),raw)
    def test_post_replace_reconcile(self):
        w=self.commit(self.create());p=self.stage(w,edited(w,30));n=self.render.call_count
        with patch.object(self.server.library.active._store,'_sync_directory',side_effect=OSError('injected')):x=self.approve(w,p,503)
        self.assertTrue(x['status']['reconciliation_required']);y=self.call('reconcile',{'handle':w['handle']});self.assertEqual(y['outcome'],'CONFIRMED');self.assertEqual(y['work']['confirmed']['svg'],p['preview']['svg']);self.assertEqual(n,self.render.call_count)
    def test_cas_conflict(self):
        w=self.commit(self.create());p=self.stage(w,edited(w,30));other=f.DurableWork.open(self.root/'a');q=edited(w,40);other.stage_e2b(**q,**f.revisions(other));out=other.preview(**f.revisions(other));other.confirm(**other.review(preview_id=out['preview_id'],receipt_sha256=out['receipt_sha256'],**f.revisions(other)));raw=self.raw();self.approve(w,p,409);self.call('reconcile',{'handle':w['handle']},409);self.assertEqual(self.raw(),raw)
    def test_two_independent_works(self):
        a=self.commit(self.create('a'));raw=self.raw();self.call('close',args(a));b=self.commit(self.create('b'));self.assertNotEqual(a['status']['work_id'],b['status']['work_id']);self.assertEqual(self.raw(),raw);self.assertEqual(len(self.call('list',{})['works']),2)
    def test_invalid_input_no_directory(self):
        p=pair();p['preset']['rules'][0]['unit']='seconds';self.call('create',{'name':'a',**p},400);self.assertEqual(list(self.root.iterdir()),[])
    def test_corrupt_archive_rejected(self):
        w=self.commit(self.create());self.call('close',args(w));p=self.root/'a'/'live.json';p.write_bytes(b'{}');self.call('open',{'name':'a'},400);self.assertEqual(p.read_bytes(),b'{}')

    def test_ui_routes_and_retained_preview(self):
        server=self.server
        for path,needle in [('/',b'confirmwork'),('/app.js',b'api/library/confirm'),('/style.css',b'.library'),('/api/catalog',b'WildFlowers')]:
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=20)
            try:
                conn.request('GET',path,headers={'Host':server.host});r=conn.getresponse();raw=r.read();self.assertEqual(r.status,200);self.assertIn(needle,raw)
            finally:conn.close()
        # Original F1 free-preview route remains available, no library work created.
        conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=20)
        try:
            conn.request('POST','/api/preview',body=json.dumps(pair()),headers={'Host':server.host,'Origin':server.origin,'X-DiGEST-Token':server.token,'Content-Type':'application/json'});r=conn.getresponse();x=json.loads(r.read());self.assertEqual(r.status,200);self.assertIsNotNone(x['preview'])
        finally:conn.close()
        self.assertEqual(list(self.root.iterdir()),[])
    def test_studio_missing_preserves_confirmed(self):
        w=self.commit(self.create(renderer='studio37'));raw=self.raw();p=self.stage(w,edited(w,None));self.assertEqual(p['plan']['status'],'HOLD');self.assertEqual(self.raw(),raw);self.assertEqual(w['status']['live_revision'],1)
