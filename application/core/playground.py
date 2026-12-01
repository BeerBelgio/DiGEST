"""Private Studio 37 playground. Local loopback only; no DES or publisher."""
import argparse, base64, io, json, os, secrets, sys, tempfile, threading, zipfile
from copy import deepcopy
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'runtime'))
from contract import canonical, digest, strict_load, validate, read_bundle
from renderer_registry import render, REGISTRY, metric_fixture
import mapping_lab as mapping

def generate(doc,previous=None):
    return render("studio37",doc,previous).checkpoint
MAX_BODY=65536
FIXTURES=('initial','advance','regression')
def fixture(name):
    if name not in FIXTURES: raise ValueError('Fixture sconosciuta')
    return strict_load((ROOT/'runtime'/'fixtures'/f'{name}.json').read_bytes())
def pack(doc,bundle):
    validate(doc);read_bundle(bundle)
    return canonical({'schema':'studio37-playground-session/0.1','input':doc,'bundle':base64.b64encode(bundle).decode(),'bundle_sha256':digest(bundle)})
def unpack(data):
    if len(data)>9_000_000: raise ValueError('Sessione troppo grande')
    d=strict_load(data)
    if set(d)!={'schema','input','bundle','bundle_sha256'} or d['schema']!='studio37-playground-session/0.1':raise ValueError('Sessione non valida')
    bundle=base64.b64decode(d['bundle'],validate=True)
    if digest(bundle)!=d['bundle_sha256']:raise ValueError('Checksum sessione non valido')
    validate(d['input']);_,state,report=read_bundle(bundle)
    if report['counts']!=d['input']['counts'] or set(state['projects'])!={r['id'] for r in d['input']['nuclei']}:raise ValueError('Input e bundle non coerenti')
    # Recovery of local files only. Re-render to reject tampering or divergence.
    if generate(d['input'],state)!=bundle:raise ValueError('Sessione non riproducibile')
    return d['input'],bundle
def write_atomic(path,data):
    if path.exists() and path.read_bytes()==data:return False
    fd,tmp=tempfile.mkstemp(prefix='.studio37-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)
    return True
class Lab:
    def __init__(self,workspace):
        self.workspace=Path(workspace).resolve();self.workspace.mkdir(parents=True,exist_ok=True)
        self.current=self.workspace/'current.json';self.saved=self.workspace/'checkpoint.json';self.lock=threading.RLock();self.rev=0
        if self.current.exists():self.doc,self.bundle=unpack(self.current.read_bytes())
        else:
            self.doc=fixture('initial');self.bundle=generate(self.doc);write_atomic(self.current,pack(self.doc,self.bundle))
    def view(self,doc=None,bundle=None):
        doc=self.doc if doc is None else doc;bundle=self.bundle if bundle is None else bundle
        svg,state,report=read_bundle(bundle)
        return {'revision':self.rev,'input':doc,'state':state,'report':report,'svg':base64.b64encode(svg).decode(),'bundle_sha256':digest(bundle),'checkpoint_saved':self.saved.is_file()}
    def change(self,doc,bundle):
        changed=write_atomic(self.current,pack(doc,bundle))
        if changed:self.doc,self.bundle=deepcopy(doc),bundle;self.rev+=1
        return {**self.view(),'changed':changed}
    def action(self,name,args):
        with self.lock:
            if type(args.get('revision')) is not int or args['revision']!=self.rev:raise Conflict('Stato cambiato: ricarica prima di continuare')
            if name=='import-session':
                raw=args.get('json')
                if not isinstance(raw,str):raise ValueError('Sessione non valida')
                return self.change(*unpack(raw.encode('utf-8')))
            if name=='validate-input':
                raw=args.get('json')
                if not isinstance(raw,str) or len(raw.encode('utf-8'))>32768:raise ValueError('JSON locale non valido o troppo grande')
                doc=strict_load(raw);validate(doc);return doc
            if name in ('preview','apply'):
                doc=args['input'];validate(doc);bundle=generate(doc,read_bundle(self.bundle)[1])
                if name=='preview':return self.view(doc,bundle)
                if args.get('candidate_sha256')!=digest(bundle):raise Conflict('Anteprima non corrispondente: rigenera prima di applicare')
                return self.change(doc,bundle)
            if name=='save':
                if self.saved.exists():unpack(self.saved.read_bytes())
                changed=write_atomic(self.saved,pack(self.doc,self.bundle));return {**self.view(),'changed':changed}
            if name=='restore':
                if not self.saved.is_file():raise ValueError('Nessun checkpoint salvato')
                return self.change(*unpack(self.saved.read_bytes()))
            if name=='reset':
                doc=fixture('initial');return self.change(doc,generate(doc))
            if name=='replay':
                candidate=generate(self.doc,read_bundle(self.bundle)[1])
                if candidate!=self.bundle:raise ValueError('Replay divergente: stato non modificato')
                return {**self.view(),'changed':False}
            raise ValueError('Azione sconosciuta')
class Conflict(ValueError):pass
class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,lab,port=0):
        self.lab=lab;self.token=secrets.token_urlsafe(32);super().__init__(('127.0.0.1',port),Handler)
        self.origin=f'http://127.0.0.1:{self.server_port}'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,status,body,mime='application/json; charset=utf-8',filename=None):
        if not isinstance(body,bytes):body=canonical(body)
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers();self.wfile.write(body)
    def valid_host(self):return self.headers.get('Host')==self.server.origin.removeprefix('http://')
    def do_GET(self):
        if not self.valid_host():return self.send(403,{'error':'Host non valido'})
        if self.path in ('/','/app.js','/style.css','/mapping','/mapping.js','/mapping.css'):
            name,mime={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css'),'/mapping':('mapping.html','text/html'),'/mapping.js':('mapping.js','text/javascript'),'/mapping.css':('mapping.css','text/css')}[self.path]
            data=(ROOT/'web'/name).read_bytes()
            if self.path in ('/','/mapping'):data=data.replace(b'__LOCAL_TOKEN__',self.server.token.encode())
            return self.send(200,data,mime+'; charset=utf-8')
        if self.headers.get('X-Studio37-Token')!=self.server.token:return self.send(403,{'error':'Token locale richiesto'})
        with self.server.lab.lock:
            if self.path=='/api/mapping/demo':return self.send(200,{'session':mapping.demo(),'bars':mapping.bar_preset(),'targets':{k:mapping.targets(k) for k in REGISTRY}})
            if self.path=='/api/mapping/live':
                a=mapping.live_anchor();return self.send(200,{'svg':base64.b64encode(a.svg).decode(),'sha256':digest(a.svg),'source':'SYNTHETIC_NOT_LIVE'})
            if self.path=='/api/renderers':return self.send(200,list(REGISTRY.values()))
            if self.path=='/api/probe/fixture':return self.send(200,metric_fixture())
            if self.path=='/api/export/session':return self.send(200,pack(self.server.lab.doc,self.server.lab.bundle),filename='studio37-session.json')
            if self.path=='/api/current':return self.send(200,self.server.lab.view())
            if self.path.startswith('/api/fixture/'):
                try:return self.send(200,fixture(self.path.rsplit('/',1)[-1]))
                except ValueError as e:return self.send(400,{'error':str(e)})
            if self.path=='/api/export/svg':return self.send(200,read_bundle(self.server.lab.bundle)[0],'image/svg+xml','studio37.svg')
            if self.path=='/api/export/bundle':return self.send(200,self.server.lab.bundle,'application/zip','studio37-checkpoint.zip')
            if self.path=='/api/export/input':return self.send(200,self.server.lab.doc,filename='studio37-input.json')
        return self.send(404,{'error':'Risorsa sconosciuta'})
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin')!=self.server.origin or self.headers.get('X-Studio37-Token')!=self.server.token:return self.send(403,{'error':'Origine o token non valido'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            limit=10_000_000 if self.path=='/api/import-session' else MAX_BODY
            if not 0<n<=limit or self.headers.get_content_type()!='application/json':raise ValueError('Richiesta non valida')
            args=strict_load(self.rfile.read(n))
            if not isinstance(args,dict) or not self.path.startswith('/api/'):raise ValueError('Richiesta non valida')
            if self.path=='/api/mapping/preview':
                result=mapping.preview(args['session']);result['svg']=base64.b64encode(result['svg']).decode();return self.send(200,result)
            if self.path=='/api/probe/render':
                result=render('signal-bars',args.get('input'))
                return self.send(200,{'svg':base64.b64encode(result.svg).decode(),'sha256':digest(result.svg),'state':result.state,'report':result.report})
            return self.send(200,self.server.lab.action(self.path[5:],args))
        except Conflict as e:return self.send(409,{'error':str(e)})
        except (ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:return self.send(400,{'error':str(e)})
        except Exception as e:
            print(type(e).__name__,str(e),file=sys.stderr);return self.send(500,{'error':'Rendering fallito; ultimo stato valido preservato'})
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,default=ROOT/'workspace');p.add_argument('--port',type=int,default=8765);p.add_argument('--open-browser',action='store_true');a=p.parse_args()
    server=Server(Lab(a.workspace),a.port);print(f'Studio 37 private lab: {server.origin}',flush=True)
    if a.open_browser:
        import webbrowser
        webbrowser.open(server.origin+"/mapping")
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
