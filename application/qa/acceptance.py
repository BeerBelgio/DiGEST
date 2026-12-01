"""F4 targeted launcher/reopen gate. Only temporary works are authored."""
import base64, hashlib, http.client, json, os, re, select, signal, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
import f3_server as f3
import f1_server as f1
import digest_session as d

ROOT=Path(__file__).resolve().parents[1]
def check(ok,msg):
    if not ok:raise ValueError(msg)

def audit(w):
    lib=f3.f2.Library(w);entries=lib.entries();rows=[]
    for e in entries:
        if e['status']!='ARCHIVE_PRESENT':continue
        x=f3.read_live(lib,e['name']);rows.append({k:x[k] for k in ('name','revision','work_id','renderer','archive_sha256','svg_sha256','state_sha256')})
    return entries,rows


class Process:
    def __init__(self,w,fonts,command_factory=None):
        self.w=w;self.fonts=fonts;self.command_factory=command_factory;self.output=b''
    def __enter__(self):
        env=dict(os.environ,DIGEST_PYTHON=sys.executable,PYTHONDONTWRITEBYTECODE='1')
        cmd=self.command_factory(self.w,self.fonts) if self.command_factory else ['/bin/bash',str(ROOT/'START.command'),'--headless','--workspace',str(self.w),'--fonts',str(self.fonts)]
        self.p=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0,start_new_session=True)
        try:
            end=time.monotonic()+60
            while time.monotonic()<end:
                ready=select.select([self.p.stdout],[],[],max(0,end-time.monotonic()))[0]
                if not ready:break
                raw=os.read(self.p.stdout.fileno(),8192)
                if not raw:break
                self.output+=raw
                check(len(self.output)<256000,'Startup output budget')
                m=re.search(rb'^OPEN: (http://127\.0\.0\.1:[0-9]+)\r?\n',self.output,re.M)
                if m:
                    self.origin=m.group(1).decode();self.host=urlsplit(self.origin).netloc;self.port=urlsplit(self.origin).port
                    raw=self.get('/');match=re.search(rb'<meta name="digest-token" content="([A-Za-z0-9_-]+)">',raw)
                    check(match is not None and b'0.14.0 / STAGING' in raw,'Integrated Playground unavailable')
                    self.token=match.group(1).decode();check(b'0.14.0 / STAGING' in self.get('/live'),'Integrated LIVE unavailable')
                    for path in ('/app.js','/live.js','/style.css','/wordmark.svg'):check(len(self.get(path))>0,'Missing asset '+path)
                    return self
            raise ValueError('Launcher failed to become ready: '+self.output.decode(errors='replace')[-1800:])
        except BaseException:
            self.finish(False);raise
    def finish(self,assert_clean):
        if self.p.poll() is None:
            os.killpg(self.p.pid,signal.SIGINT)
        try:out,_=self.p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(self.p.pid,signal.SIGKILL);out,_=self.p.communicate();raise ValueError('Launcher did not stop cleanly')
        self.output+=out
        if assert_clean:
            check(self.p.returncode==0 and b'F4 POSTCHECK PASS' in self.output and b'Stopped; confirmed archives retained.' in self.output,'Launcher stop/postcheck failed: '+self.output.decode(errors='replace')[-1800:])
    def __exit__(self,typ,value,tb):self.finish(typ is None)
    def request(self,path,p=None):
        h={'Host':self.host};body=None
        if p is not None:h.update({'Origin':self.origin,'X-DiGEST-Token':self.token,'Content-Type':'application/json'});body=json.dumps(p)
        c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=120)
        try:
            c.request('GET' if p is None else 'POST',path,body=body,headers=h);r=c.getresponse();raw=r.read();check(r.status==200,'HTTP '+str(r.status)+' '+path+' '+raw[:240].decode(errors='replace'));check(r.getheader('Cache-Control')=='no-store','Cache policy changed');return raw
        finally:c.close()
    def get(self,path):return self.request(path)
    def call(self,op,p):return json.loads(self.request('/api/library/'+op,p))
    def live(self,op,p):return json.loads(self.request('/api/live/'+op,p))

def args(w):return {'handle':w['handle'],**{k:w['status'][k] for k in ('live_revision','draft_revision')}}

def gate(w,fonts,command_factory=None):
    start=time.monotonic();before=audit(w);rows=[];saved={}
    # Native calls use START.command twice. QA injection is only exercised by
    # the isolated offline test, never a selectable production launcher mode.
    with tempfile.TemporaryDirectory(prefix='digest-f4-accept-') as td:
        temp=Path(td)/'works';temp.mkdir()
        with Process(temp,fonts,command_factory) as p:
            check(p.live('list',{})['works']==[],'Temporary workspace not empty')
            for renderer in ('signal-bars','studio37'):
                demo=f1.demo(renderer);pair={k:demo[k] for k in ('dataset','preset')};x=p.call('create',{'name':renderer,**pair})
                pv=p.call('preview',args(x)|pair|{'interpret_correction':False});a=pv['preview'];x['status']=pv['status'];check(a is not None,'No actual preview')
                z=p.call('confirm',args(x)|{k:a[k] for k in ('preview_id','receipt_sha256')});confirmed=z['confirmed'];check(confirmed['svg']==a['svg'] and z['status']['live_revision']==1,'Confirm bytes changed')
                svg=base64.b64decode(confirmed['svg'],validate=True);root=ET.fromstring(svg)
                check(d.digest(svg)==confirmed['receipt']['svg_sha256'] and root.tag=='{http://www.w3.org/2000/svg}svg','SVG digest or XML mismatch')
                check((confirmed['state'] is None)==(renderer=='signal-bars'),'State mode mismatch')
                if renderer=='studio37' and not command_factory:
                    check(root.get('viewBox')=='0 0 1200 530' and len(root.findall('.//{http://www.w3.org/2000/svg}path'))>100 and not root.findall('.//{http://www.w3.org/2000/svg}text'),'Actual outlined Studio37 SVG required')
                r=p.live('read',{'name':renderer});check(r['svg']==confirmed['svg'] and r['archive_sha256']==z['status']['archive_sha256'],'LIVE mismatch')
                p.call('close',args(z));saved[renderer]=(z,r,(temp/renderer/'live.json').read_bytes())
        with Process(temp,fonts,command_factory) as p:
            check(len(p.live('list',{})['works'])==2,'Saved works missing after restart')
            for renderer,(z,r,raw) in saved.items():
                x=p.live('read',{'name':renderer});check(x['svg']==r['svg'] and x['archive_sha256']==r['archive_sha256'] and x['revision']==1,'Restart LIVE mismatch')
                y=p.call('open',{'name':renderer});check(y['confirmed']==z['confirmed'],'Restart Library mismatch');p.call('close',args(y));check((temp/renderer/'live.json').read_bytes()==raw,'Reopen changed archive')
                rows.append({'renderer':renderer,'revision':1,'svg_sha256':x['svg_sha256'],'archive_sha256':x['archive_sha256'],'exact_reopen':True})
    after=audit(w);check(after==before,'Existing workspace changed during F4 gate; HOLD')
    result={'scope':'OFFLINE_TRANSPORT_DOUBLE' if command_factory else 'NATIVE_LAUNCHER','launcher_processes':2,'preview_requests':2,'existing_confirmed_archives':len(before[1]),'existing_archives_unchanged':True,'results':rows,'elapsed_seconds':round(time.monotonic()-start,3),'browser_acceptance':'PENDING','publication_authorized':False}
    print('F4_EVIDENCE',json.dumps(result,sort_keys=True),flush=True);print('F4 HARNESS DOUBLE PASS — NOT NATIVE' if command_factory else 'F4 NATIVE APPLICATION PASS',flush=True)
    return result
