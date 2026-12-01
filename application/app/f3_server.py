"""F3 read-only LIVE view of sealed E2b archives. F2 authoring unchanged."""
import os, stat, secrets
from http.server import HTTPServer
from pathlib import Path
import f2_server as f2
import f1_server as f1
import digest_store as s
import digest_session as d
import digest_mapping_binding as m
import chronicle_adapter as c
ROOT=Path(__file__).resolve().parent

class LiveUnavailable(ValueError): pass


def read_live(library,name):
    """One bounded read of an atomically replaced file; never acquire/create a lock.
    Local trusted POSIX workspace, same assumptions as D/E. Not an fsync or recovery.
    In an active work, require disk identity with last locally acknowledged archive.
    """
    folder=library.folder(name)
    active=library.active if library.name==name else None
    if active is not None:
        status=active.status()
        if status['reconciliation_required']:
            raise s.Conflict('LIVE HOLD: reconcile uncertain save in Playground first')
        if status['archive_sha256'] is None:
            raise LiveUnavailable('No confirmed revision')
    if not folder.is_dir():raise LiveUnavailable('Work unavailable')
    try:
        fd=os.open(folder/'live.json',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError as e:raise LiveUnavailable('No confirmed archive') from e
    with os.fdopen(fd,'rb') as stream:
        f2.check(stat.S_ISREG(os.fstat(stream.fileno()).st_mode),'Invalid archive type')
        raw=stream.read(s.MAX_FILE+1)
    sha=d.digest(raw)
    if active is not None and sha!=status['archive_sha256']:
        raise s.Conflict('LIVE HOLD: archive differs from last local acknowledgment; close/reopen or reconcile explicitly')
    cur,_,origin=s.parse_envelope(raw)
    binding=cur['receipt'].get('e1_binding',{})
    f2.check(origin is not None and origin['intent'].get('e2b_pin') is not None and origin['intent']['source'] is None and binding.get('schema')==m.SCHEMA,'Only confirmed E2b root work supported')
    if active is not None:
        f2.check(cur['revision']==status['live_revision'] and cur['receipt']['work_id']==status['work_id'],'Acknowledged revision mismatch')
    a=f2.artifact(cur)
    return {'name':name,'work_id':cur['receipt']['work_id'],'revision':cur['revision'],'renderer':a['receipt']['renderer'],'svg':a['svg'],'bytes':a['bytes'],'svg_sha256':a['receipt']['svg_sha256'],'state_sha256':a['receipt']['state_sha256'],'archive_sha256':sha,'commit_id':cur['commit_id'],'commit_receipt_sha256':cur['commit_receipt_sha256'],'scope':'LAST_LOCAL_ACKNOWLEDGED' if active is not None else 'VERIFIED_ON_DISK','publication_authorized':False}

class Handler(f2.Handler):
    server_version='DiGEST-F3/0.1'
    def do_GET(self):
        files={'/':('index.html','text/html; charset=utf-8'),'/live':('live.html','text/html; charset=utf-8'),'/live.js':('live.js','application/javascript; charset=utf-8')}
        if self.path not in files:return super().do_GET()
        if not self.authorized():return
        name,mime=files[self.path];raw=(ROOT/'web'/name).read_bytes()
        if name.endswith('.html'):raw=raw.replace(b'__TOKEN__',self.server.token.encode('ascii'))
        self.reply(200,raw,mime)
    def do_POST(self):
        if not self.path.startswith('/api/live/'):return super().do_POST()
        if not self.authorized(True):return
        if self.path not in ('/api/live/list','/api/live/read'):return self.fail(404,'Unknown LIVE route')
        if self.headers.get_all('Transfer-Encoding') or self.headers.get_all('Content-Type')!=['application/json']:return self.fail(415,'JSON body required')
        try:
            lengths=self.headers.get_all('Content-Length') or [];f2.check(len(lengths)==1 and lengths[0].isdigit(),'Invalid body length');n=int(lengths[0]);f2.check(0<n<=f1.MAX_BODY,'Body budget exceeded');raw=self.rfile.read(n);f2.check(len(raw)==n,'Incomplete body');p=f1.parse_json(raw.decode('utf-8'));lib=self.server.library
            if self.path.endswith('/list'):
                c.shaped(p);out={'works':[x for x in lib.entries() if x['status']=='ARCHIVE_PRESENT'],'publication_authorized':False}
            else:
                c.shaped(p,'name');out=read_live(lib,p['name'])
        except LiveUnavailable as exc:return self.fail(404,str(exc))
        except s.Conflict as exc:return self.fail(409,str(exc))
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as exc:return self.fail(400,str(exc)[:240])
        except (OSError,RuntimeError) as exc:return self.fail(503,'LIVE unavailable; no archive modified')
        self.reply(200,out)

class Server(f2.Server):
    def __init__(self,workspace):
        self.library=f2.Library(workspace);HTTPServer.__init__(self,('127.0.0.1',0),Handler);self.token=secrets.token_urlsafe(32);self.host=f'127.0.0.1:{self.server_port}';self.origin='http://'+self.host

def serve(workspace):
    with Server(workspace) as server:
        print('DiGEST F3 — PRIVATE LOCAL PLAYGROUND & LIVE',flush=True);print('WORKSPACE:',server.library.root,flush=True);print('OPEN:',server.origin,flush=True);print('LIVE:',server.origin+'/live',flush=True);print('Stop: Ctrl+C (unconfirmed drafts are lost)',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:print('\nStopped; confirmed archives retained.',flush=True)
