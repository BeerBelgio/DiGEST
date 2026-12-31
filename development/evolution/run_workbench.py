"""Opt-in UI on the existing F3 loopback server and frozen F4 core.
Centric uses a separate local process to isolate runtime imports, not a service.
"""
import argparse,base64,hashlib,importlib.util,json,os
from pathlib import Path
import shutil,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--workspace",type=Path,required=True)
    p.add_argument("--fonts",type=Path)
    p.add_argument("--provider",type=Path,required=True)
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--headless",action="store_true")
    p.add_argument("--check",action="store_true",help="Local API smoke, fresh empty workspace")
    a=p.parse_args()
    provider=a.provider.resolve(strict=True);reference=a.reference.resolve(strict=True)
    if hashlib.sha256(reference.read_bytes()).hexdigest()!="c03474f2111219fc9a6cf46559047a09f50aaaf38af7ad8b8638cfa70c5ef079":raise ValueError("Reference pin")
    if subprocess.check_output(["git","-C",str(provider),"rev-parse","HEAD"],text=True).strip()!="507a708ea9794ae1be118500c9c772ddd9e7f789":raise ValueError("Provider pin")
    spec=importlib.util.spec_from_file_location("f4_launch",ROOT/"application/launch.py")
    launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
    launch.verify_package()
    workspace=launch.workspace(a.workspace)
    if a.check and any(workspace.iterdir()):raise ValueError("Fresh smoke workspace required")
    source=launch.font_source(a.fonts)
    with tempfile.TemporaryDirectory(prefix="digest-evolution-") as tmp:
        tmp=Path(tmp);core=tmp/"core";draw=tmp/"draw"
        shutil.copytree(launch.CORE,core)
        launch.copy_fonts(core,source)
        draw.mkdir()
        shutil.copytree(ROOT/"runtime",draw/"runtime")
        shutil.copytree(ROOT/"development/spathiphyllum",draw/"development/spathiphyllum")
        shutil.copyfile(ROOT/"renderer_registry.py",draw/"renderer_registry.py")
        launch.copy_fonts(draw,source)
        launch.install_paths(core)
        import digest_session as d
        d.verify_runtime()
        import f3_server as f3
        import f1_server as f1
        import digest_recovery as recovery
        import digest_store as store
        import f2_server as f2
        import secrets
        env={**os.environ,"PYTHONPATH":os.pathsep.join(map(str,(draw,provider,draw/"runtime")))}
        def worker(payload):
            r=subprocess.run([sys.executable,"-B",str(HERE/"centric_lab.py"),str(reference)],
                             input=json.dumps(payload).encode(),capture_output=True,env=env,cwd=draw,timeout=180)
            if r.returncode:raise ValueError("Centric lab: "+r.stderr.decode(errors="replace")[-500:])
            return json.loads(r.stdout)
        class Handler(f3.Handler):
            def do_GET(self):
                files={"/":("app.html","text/html; charset=utf-8"),"/evolution.js":("evolution.js","application/javascript; charset=utf-8"),"/evolution.css":("evolution.css","text/css; charset=utf-8")}
                if self.path=="/legacy":
                    if not self.authorized():return
                    return self.reply(200,(ROOT/"application/app/web/index.html").read_bytes().replace(b"__TOKEN__",self.server.token.encode()),"text/html; charset=utf-8")
                if self.path not in files:return super().do_GET()
                if not self.authorized():return
                name,mime=files[self.path]
                self.reply(200,(HERE/name).read_bytes().replace(b"__TOKEN__",self.server.token.encode()),mime)
            def do_POST(self):
                if not self.path.startswith("/api/evolution/"):return super().do_POST()
                if not self.authorized(True):return
                try:
                    if self.headers.get_all("Transfer-Encoding") or self.headers.get_all("Content-Type")!=["application/json"]:raise ValueError("JSON body required")
                    lens=self.headers.get_all("Content-Length") or []
                    if len(lens)!=1 or not lens[0].isdigit() or not 0<int(lens[0])<=f1.MAX_BODY:raise ValueError("Body budget")
                    raw=self.rfile.read(int(lens[0]))
                    if len(raw)!=int(lens[0]):raise ValueError("Incomplete body")
                    q=f1.parse_json(raw.decode());op=self.path.rsplit("/",1)[1]
                    s=self.server
                    if op=="reference":
                        if q:raise ValueError("Unexpected fields")
                        out=worker({"op":"reference"})
                    elif op=="render":
                        s.lab_pending=None
                        if set(q)!={"input","mode","correction","verified_removals"}:raise ValueError("Unexpected fields")
                        out=worker({"op":"render",**q,"current":s.lab_current if q["mode"]=="B" else None})
                        if out["status"]=="READY" and q["mode"]=="B":
                            key=secrets.token_urlsafe(24);s.lab_pending=(key,out["state"],out["svg_sha256"]);out["preview_id"]=key
                    elif op=="confirm":
                        if s.lab_pending is None or set(q)!={"preview_id","svg_sha256"} or (q["preview_id"],q["svg_sha256"])!=(s.lab_pending[0],s.lab_pending[2]):raise ValueError("Stale B preview")
                        s.lab_current=s.lab_pending[1];s.lab_pending=None
                        out={"status":"CONFIRMED_IN_SESSION","revision":s.lab_current["revision"]}
                    elif op=="reset":
                        if q!={"confirm":True}:raise ValueError("Explicit reset required")
                        s.lab_current=s.lab_pending=None;out={"status":"RESET"}
                    elif op=="checkpoint":
                        lib=s.library;work=lib.authorize(q)
                        if set(q)!={"handle","live_revision","draft_revision"}:raise ValueError("Checkpoint fields")
                        lib.match_rev(work,q);st=work.status()
                        if st["reconciliation_required"] or st["archive_sha256"] is None:raise ValueError("No acknowledged checkpoint")
                        cp=recovery.capture(lib.folder(lib.name),expected_archive_sha256=st["archive_sha256"])
                        cur,prev=store.parse(cp["archive"])
                        out={"archive":base64.b64encode(cp["archive"]).decode(),"receipt":cp["receipt"],
                             "current":f2.artifact(cur),"previous":f2.artifact(prev)}
                    else:return self.fail(404,"Unknown evolution route")
                    self.reply(200,out)
                except (ValueError,TypeError,KeyError,AttributeError,RuntimeError,OSError,subprocess.TimeoutExpired) as exc:self.fail(400,str(exc)[:500])
        with f3.Server(workspace) as server:
            server.RequestHandlerClass=Handler
            server.lab_current=server.lab_pending=None
            if a.check:
                import test_workbench
                test_workbench.check(server)
                return
            print("DiGEST Evolution / local candidate:",server.origin,flush=True)
            print("Legacy UI:",server.origin+"/legacy",flush=True)
            if not a.headless:
                import webbrowser
                webbrowser.open(server.origin)
            try:server.serve_forever()
            except KeyboardInterrupt:pass
if __name__=="__main__":main()
