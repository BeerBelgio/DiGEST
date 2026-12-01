"""Private F2 transport over frozen D/E. No independent persistence format."""
import base64, re, secrets, stat, json, os, argparse
from pathlib import Path
from http.server import HTTPServer
import f1_server as f
import digest_session as d
import digest_ingress as i
import digest_mapping_binding as m
import digest_store as s
import digest_live as l
import digest_stateful_binding as sb
import e2b_mapping as e
from digest_durable import DurableWork
import mapping_lab
import chronicle_adapter as c
ROOT=Path(__file__).resolve().parent
NAME=re.compile(r'[a-z0-9][a-z0-9-]{0,47}\Z')
MAX_WORKS=100
ROUTES={'list','create','open','close','plan','preview','confirm','reconcile','resume'}

def check(ok,msg):
    if not ok: raise ValueError(msg)

def revisions(work):
    status=work.status();return {k:status[k] for k in ('live_revision','draft_revision')}

def artifact(x):
    if x is None:return None
    r=x['receipt']; svg=x['svg']; check(d.digest(svg)==r['d1_receipt']['svg_sha256'],'SVG mismatch')
    return {'svg':base64.b64encode(svg).decode('ascii'),'bytes':len(svg),'receipt':r['d1_receipt'],'state':x['state'],'preview_id':x['preview_id'],'receipt_sha256':x['receipt_sha256'],'binding':r['e1_binding'],'revision':x.get('revision')}

class Library:
    def __init__(self,root):
        root=Path(root);check(root.is_absolute() and root.is_dir() and not root.is_symlink(),'Explicit existing workspace required');self.root=root.resolve(strict=True);self.active=None;self.name=None;self.handle=None;self.pending=None;self.initial=None
    def entries(self):
        rows=[]
        for p in sorted(self.root.iterdir()):
            if not NAME.fullmatch(p.name) or p.is_symlink() or not p.is_dir():continue
            check(len(rows)<MAX_WORKS,'Library capacity reached')
            a=p/'live.json'; rows.append({'name':p.name,'status':'ARCHIVE_PRESENT' if a.is_file() and not a.is_symlink() else 'UNCONFIRMED_OR_UNAVAILABLE'})
        return rows
    def folder(self,name):
        check(type(name) is str and NAME.fullmatch(name) is not None,'Name: 1–48 lowercase letters, digits or hyphens');p=self.root/name;check(not p.is_symlink(),'Symlink work forbidden');return p
    def view(self):
        w=self.active;cur=w.current();b=self.initial if cur is None else cur['receipt']['e1_binding'];return {'name':self.name,'handle':self.handle,'status':w.status(),'dataset':b['dataset'],'preset':b['preset'],'targets':mapping_lab.targets(b['preset']['renderer']),'confirmed':artifact(cur),'publication_authorized':False}
    def activate(self,name,w,initial=None):
        self.active=w;self.name=name;self.handle=secrets.token_urlsafe(24);self.pending=None;self.initial=initial;return self.view()
    def authorize(self,p):
        check(self.active is not None and type(p.get('handle')) is str and secrets.compare_digest(p['handle'],self.handle),'Work handle stale; reopen explicitly');return self.active
    def match_rev(self,w,p):
        check(all(type(p[k]) is int and p[k]==v for k,v in revisions(w).items()),'Work revisions changed; reload explicitly')
    def dispatch(self,op,p):
        if op=='list':
            c.shaped(p);return {'works':self.entries(),'publication_authorized':False}
        if op=='resume':
            c.shaped(p);check(self.active is not None,'No active work to resume');self.handle=secrets.token_urlsafe(24);self.pending=None;return self.view()
        if op in ('create','open'):
            check(self.active is None,'Close current work explicitly first')
            if op=='create':
                c.shaped(p,'name','dataset','preset');folder=self.folder(p['name']);check(not folder.exists(),'Work name already reserved; no overwrite');check(len(self.entries())<MAX_WORKS,'Library capacity reached')
                pair={k:p[k] for k in ('dataset','preset')};out=f.evaluate(pair,render=False);check(out['plan']['status']=='READY','Mapping HOLD; resolve before creation')
                m.pin(p['preset'],p['dataset']['source']['instance']);folder.mkdir(mode=0o700)
                w=DurableWork.create_e2b(folder,preset=p['preset'],source_instance=p['dataset']['source']['instance']);return self.activate(p['name'],w,pair)
            c.shaped(p,'name');folder=self.folder(p['name']);check(folder.is_dir(),'Work unavailable');check(not (folder/'live.json').is_symlink() and (folder/'live.json').is_file(),'No confirmed archive');w=DurableWork.open(folder);cur=w.current();check(cur['receipt'].get('e1_binding',{}).get('schema')==m.SCHEMA and w.origin()['intent'].get('e2b_pin') is not None,'Only confirmed E2b root work supported');check(w.origin()['intent']['source'] is None,'Historical fork UI deferred');return self.activate(p['name'],w)
        w=self.authorize(p)
        if op=='close':
            c.shaped(p,'handle','live_revision','draft_revision');self.match_rev(w,p);check(not w.status()['reconciliation_required'],'Reconcile before closing');self.active=self.name=self.handle=self.pending=self.initial=None;return {'closed':True,'publication_authorized':False}
        if op=='reconcile':
            c.shaped(p,'handle');check(w.status()['reconciliation_required'],'No uncertain save');result=w.reconcile();self.pending=None;return {'outcome':result['outcome'],'work':self.view()}
        if op in ('plan','preview'):
            c.shaped(p,'handle','live_revision','draft_revision','dataset','preset','interpret_correction');self.match_rev(w,p);self.pending=None;check(not w.status()['reconciliation_required'],'Reconcile before staging');check(type(p['interpret_correction']) is bool,'Explicit correction flag required');cur=w.current();binding=self.initial if cur is None else cur['receipt']['e1_binding'];check(c.canonical(p['preset'])==c.canonical(binding['preset']),'Preset fixed for lifetime of work');check(p['dataset']['source']==binding['dataset']['source'],'Source fixed for lifetime of work');anchor=None
            if p['preset']['renderer']=='studio37':anchor=sb.template()['anchor'] if cur is None else d.make_anchor(cur['input'],cur['state'])
            plan,_=e.compile_plan(p['dataset'],p['preset'],anchor=anchor)
            if plan['status']!='READY' or op=='plan':return {'plan':plan,'preview':None,'status':w.status(),'publication_authorized':False}
            w.stage_e2b(dataset=p['dataset'],preset=p['preset'],interpret_correction=p['interpret_correction'],**revisions(w));x=w.preview(**revisions(w));self.pending=(x['preview_id'],x['receipt_sha256'],revisions(w));return {'plan':plan,'preview':artifact(x),'status':w.status(),'publication_authorized':False}
        if op=='confirm':
            c.shaped(p,'handle','live_revision','draft_revision','preview_id','receipt_sha256');self.match_rev(w,p);check(self.pending==(p['preview_id'],p['receipt_sha256'],revisions(w)),'No matching pending preview');check(not w.status()['reconciliation_required'],'Reconcile before confirmation');a=w.review(preview_id=p['preview_id'],receipt_sha256=p['receipt_sha256'],**revisions(w));self.pending=None
            w.confirm(**a);return self.view()
        raise ValueError('Unknown operation')

class Handler(f.Handler):
    server_version='DiGEST-F2/0.1'
    def do_GET(self):
        files={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','application/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
        if self.path not in files:return super().do_GET()
        if not self.authorized():return
        name,mime=files[self.path];raw=(ROOT/'web'/name).read_bytes()
        if name=='index.html':raw=raw.replace(b'__TOKEN__',self.server.token.encode('ascii'))
        self.reply(200,raw,mime)
    def do_POST(self):
        prefix='/api/library/'
        if not self.path.startswith(prefix):return super().do_POST()
        if not self.authorized(True):return
        op=self.path[len(prefix):]
        if op not in ROUTES:return self.fail(404,'Unknown library route')
        if self.headers.get_all('Transfer-Encoding') or self.headers.get_all('Content-Type')!=['application/json']:return self.fail(415,'JSON body required')
        try:
            lengths=self.headers.get_all('Content-Length') or [];check(len(lengths)==1 and lengths[0].isdigit(),'Invalid body length');n=int(lengths[0]);check(0<n<=f.MAX_BODY,'Body budget exceeded');raw=self.rfile.read(n);check(len(raw)==n,'Incomplete body');p=f.parse_json(raw.decode('utf-8'));check(type(p) is dict,'JSON object required');out=self.server.library.dispatch(op,p)
        except (s.Conflict,l.Conflict) as exc:return self.problem(409,str(exc))
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as exc:return self.problem(400,str(exc))
        except (OSError,RuntimeError) as exc:return self.problem(503,'Local operation failed; inspect status or reconcile if required')
        self.reply(200,out)
    def problem(self,code,msg):
        w=self.server.library.active;self.reply(code,{'error':msg[:240],'status':None if w is None else w.status(),'publication_authorized':False})

class Server(f.Server):
    def __init__(self,workspace):
        self.library=Library(workspace);HTTPServer.__init__(self,('127.0.0.1',0),Handler);self.token=secrets.token_urlsafe(32);self.host=f'127.0.0.1:{self.server_port}';self.origin='http://'+self.host

def serve(workspace):
    with Server(workspace) as server:
        print('DiGEST F2 — PRIVATE LOCAL WORKSPACE',flush=True);print('WORKSPACE:',server.library.root,flush=True);print('OPEN:',server.origin,flush=True);print('Stop: Ctrl+C (unconfirmed drafts are lost)',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:print('\nStopped; confirmed archives retained.',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True,type=Path);serve(p.parse_args().workspace)
