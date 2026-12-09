"""Isolated B2 API runner and qualification, not a new server.
Uses the original F4 manifest, sealed core and original font validation.
"""
import argparse,hashlib,importlib.util,io,json,os,shutil,subprocess,sys,tarfile,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PINS={"runtime":"cf4dd2af77b0c86498f50939fae25aa9b1cd221b",
      "development/spathiphyllum":"933eefaa9d333b04d8ad66826f18c0652c914c79",
      "renderer_registry.py":"2b78bc9e5f030aa4389d76df91d02b7861e80ca1",
      "application":"e2550e9d507158eb2fca1379ab28bc4a8e99c5e2"}
def git(root,*args):return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()
def need(ok,msg):
    if not ok:raise ValueError(msg)
_used=False
def run(a,operation):
    """Run one explicit backend operation in an isolated interpreter.
    The caller owns the workspace and must select the operation. No server,
    implicit work creation, automatic recovery or retained module reuse.
    """
    global _used
    need(not _used,"Use a fresh interpreter for each runtime")
    _used=True
    return _run(a,operation)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--workspace",type=Path,required=True)
    p.add_argument("--provider",type=Path,required=True)
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--fonts",type=Path)
    p.add_argument("--phase",choices=("first","reopen","fork-reopen"),required=True)
    p.add_argument("--legacy-overlay",action="store_true")
    p.add_argument("--expected-sha")
    p.add_argument("--expected-work")
    a=p.parse_args()
    def operation(workspace,worker):
        import test_durable_centric as test
        if a.phase=="first":
            need(not any(workspace.iterdir()),"Fresh workspace required")
            test.first(workspace,worker)
        elif a.phase=="reopen":
            need(a.expected_sha and a.expected_work,"Independent reopen authority required")
            test.reopen(workspace,a.expected_sha,a.expected_work,worker)
            import test_historical_fork as fork
            fork.first(workspace,worker)
        else:
            need(a.expected_sha and a.expected_work,"Independent fork reopen authority required")
            import test_historical_fork as fork
            fork.reopen(workspace,a.expected_sha,a.expected_work,worker)
            fork.regressions()
    run(a,operation)

def _run(a,operation):
    provider=a.provider.resolve(strict=True);reference=a.reference.resolve(strict=True)
    need(git(provider,"rev-parse","HEAD")=="507a708ea9794ae1be118500c9c772ddd9e7f789","Provider pin")
    need(not git(provider,"status","--porcelain","--untracked-files=no"),"Dirty provider")
    need(hashlib.sha256(reference.read_bytes()).hexdigest()=="c03474f2111219fc9a6cf46559047a09f50aaaf38af7ad8b8638cfa70c5ef079","Reference pin")
    for path,pin in PINS.items():
        need(git(ROOT,"rev-parse","HEAD:"+path)==pin,"Shared source drift: "+path)
    need(not git(ROOT,"status","--porcelain","--untracked-files=no"),"Tracked worktree changed")
    spec=importlib.util.spec_from_file_location("f4_launch",ROOT/"application/launch.py")
    launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
    launch.verify_package();workspace=launch.workspace(a.workspace)
    source=launch.font_source(a.fonts)
    with tempfile.TemporaryDirectory(prefix="digest-b2-") as tmp:
        tmp=Path(tmp);core=tmp/"core";draw=tmp/"draw"
        shutil.copytree(launch.CORE,core);launch.copy_fonts(core,source)
        draw.mkdir()
        archive=subprocess.check_output(["git","-C",str(ROOT),"archive","HEAD","runtime","development/spathiphyllum","renderer_registry.py"])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tf:tf.extractall(draw,filter="data")
        launch.copy_fonts(draw,source)
        if getattr(a,'legacy_overlay',False):
            need(a.phase=='first','Legacy overlay reserved for compatibility witness')
            import durable_overlay
            durable_overlay.apply(core)
        else:
            import candidate_core
            print('CORE_CANDIDATE',candidate_core.stage(core),flush=True)
        launch.install_paths(core)
        import digest_session as d
        d.verify_runtime()
        import centric_session as c
        env={**os.environ,"PYTHONPATH":os.pathsep.join(map(str,(draw,provider,draw/"runtime")))}
        def worker(payload):
            result=subprocess.run([sys.executable,"-B",str(HERE/"centric_lab.py"),str(reference)],cwd=draw,env=env,
                                  input=json.dumps(payload).encode(),capture_output=True,timeout=180)
            need(result.returncode==0,"Centric worker: "+result.stderr.decode(errors="replace")[-1000:])
            return json.loads(result.stdout)
        c.configure(worker)
        result=operation(workspace,worker)
    launch.verify_package()
    return result
if __name__=="__main__":main()
