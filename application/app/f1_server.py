"""F1 private preview-only surface. Calls frozen E2b/D1; no work/archive writes."""
import base64, json, secrets
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import chronicle_adapter as c
import digest_ingress as i
import digest_session as d
import digest_stateful_binding as sb
import e2b_mapping as e
import mapping_lab as m

ROOT=Path(__file__).resolve().parent
NAMES={'signal-bars':'Signal Bars','studio37':'Spatophillium'}
MAX_BODY=256*1024

def demo(renderer):
    if renderer not in NAMES: raise ValueError('Renderer unavailable')
    rows=[i.metric('activity','Activity','events',12,'MANUAL_SYNTHETIC'),i.metric('cycles','Cycles','events',4,'MANUAL_SYNTHETIC'),i.metric('commits','Commits','events',24,'MANUAL_SYNTHETIC')]
    dataset=i.manual(rows,instance='f1-synthetic-demo')
    targets=['bar:1','bar:2','bar:3'] if renderer=='signal-bars' else ['nucleus:0:observed','nucleus:0:cycles','count:COMMITS']
    p={'schema':e.SCHEMA,'id':renderer+'-demo','revision':1,'renderer':renderer,'rules':[{'source':r['id'],'unit':r['unit'],'target':t,'gain':1,'missing':'PROPAGATE_NULL' if renderer=='signal-bars' else 'HOLD'} for r,t in zip(rows,targets)],'excluded':[]}
    return {'dataset':dataset,'preset':p,'targets':m.targets(renderer)}

def catalog():
    return {'renderers':[{'id':k,'name':v,'available':True,'targets':m.targets(k),'stateful':k=='studio37'} for k,v in NAMES.items()]+[{'id':'wildflowers','name':'WildFlowers','available':False,'reason':'Legacy private native PASS; separate integration and rights gate pending'}], 'scope':'SYNTHETIC_PREVIEW_ONLY','publication_authorized':False}

def parse_json(raw):
    return json.loads(raw,object_pairs_hook=c.unique_pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))

def evaluate(payload,*,render):
    c.shaped(payload,'dataset','preset')
    preset=payload['preset']; c.check(type(preset) is dict and type(preset.get('renderer')) is str and preset['renderer'] in NAMES,'Renderer unavailable')
    a=sb.template()['anchor'] if preset['renderer']=='studio37' else None
    plan,session=e.compile_plan(payload['dataset'],preset,anchor=a)
    out={'plan':plan,'preview':None,'publication_authorized':False}
    if render and session is not None:
        result=d.preview(session,expected_sha256=d.digest(session))
        svg=result['svg']; receipt=result['receipt']
        c.check(type(svg) is bytes and 0<len(svg)<=6_000_000 and receipt['svg_sha256']==d.digest(svg) and receipt['session_sha256']==plan['session_sha256'] and receipt['renderer']==preset['renderer'] and receipt['publication_authorized'] is False,'Invalid preview result')
        out['preview']={'svg':base64.b64encode(svg).decode('ascii'),'receipt':receipt,'state':result['state'],'bytes':len(svg)}
    return out

class Server(HTTPServer):
    def __init__(self):
        super().__init__(('127.0.0.1',0),Handler)
        self.token=secrets.token_urlsafe(32)
        self.host=f'127.0.0.1:{self.server_port}'
        self.origin='http://'+self.host
    def get_request(self):
        s,a=super().get_request();s.settimeout(30);return s,a

class Handler(BaseHTTPRequestHandler):
    server_version='DiGEST-F1/0.1'
    def log_message(self,*args):pass
    def reply(self,status,data,mime='application/json; charset=utf-8'):
        if not isinstance(data,bytes):data=c.canonical(data)
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'");self.end_headers();self.wfile.write(data)
    def fail(self,status,msg):self.reply(status,{'error':msg,'publication_authorized':False})
    def authorized(self,post=False):
        if self.headers.get_all('Host')!=[self.server.host]:self.fail(403,'Host forbidden');return False
        if post and (self.headers.get_all('Origin')!=[self.server.origin] or self.headers.get_all('X-DiGEST-Token')!=[self.server.token]):self.fail(403,'Local request authorization required');return False
        return True
    def do_GET(self):
        if not self.authorized():return
        if self.path=='/api/catalog':return self.reply(200,catalog())
        if self.path.startswith('/api/demo/') and self.path[len('/api/demo/'):] in NAMES:return self.reply(200,demo(self.path[len('/api/demo/'):]))
        files={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','application/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
        if self.path=='/wordmark.svg':return self.reply(200,(d.ROOT/'docs/assets/digest-wordmark-black.svg').read_bytes(),'image/svg+xml')
        if self.path not in files:return self.fail(404,'Unknown route')
        file,mime=files[self.path];raw=(ROOT/'web'/file).read_bytes()
        if file=='index.html':raw=raw.replace(b'__TOKEN__',self.server.token.encode('ascii'))
        self.reply(200,raw,mime)
    def do_POST(self):
        if not self.authorized(True):return
        if self.path not in ('/api/plan','/api/preview','/api/import'):return self.fail(404,'Unknown route')
        if self.headers.get_all('Transfer-Encoding') or self.headers.get_all('Content-Type')!=['application/json']:return self.fail(415,'JSON body required')
        try:
            lengths=self.headers.get_all('Content-Length') or [];c.check(len(lengths)==1 and lengths[0].isdigit(),'Invalid body length');n=int(lengths[0]);c.check(0<n<=MAX_BODY,'Body budget exceeded');raw=self.rfile.read(n);c.check(len(raw)==n,'Incomplete body');payload=parse_json(raw.decode('utf-8'))
            if self.path=='/api/import':
                c.shaped(payload,'part','raw','other');c.check(payload['part'] in ('dataset','preset') and type(payload['raw']) is str,'Invalid import')
                obj=parse_json(payload['raw']);pair={'dataset':obj,'preset':payload['other']} if payload['part']=='dataset' else {'dataset':payload['other'],'preset':obj}
                result=evaluate(pair,render=False);result['imported']=obj
            else:result=evaluate(payload,render=self.path=='/api/preview')
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as ex:return self.fail(400,str(ex)[:240])
        except (OSError,RuntimeError) as ex:return self.fail(503,'Renderer unavailable; check local runtime prerequisites')
        self.reply(200,result)

def serve(open_browser=False):
    import webbrowser
    with Server() as server:
        print('DiGEST F1 — PRIVATE PREVIEW ONLY',flush=True);print('OPEN:',server.origin,flush=True);print('Stop: Ctrl+C',flush=True)
        if open_browser:webbrowser.open(server.origin)
        try:server.serve_forever()
        except KeyboardInterrupt:print('\nStopped; no work saved.',flush=True)
