"""Stable process-scoped headless entry for future application integration.
Use Python -B and explicit absolute paths. No server, auto-start, migration or UI.
"""
import argparse,json,platform,sys
from pathlib import Path
from types import SimpleNamespace
import run_b2

def run(*,workspace,provider,reference,fonts,operation):
    """Call operation(workspace, Engine) inside a single verified candidate runtime.
    Handles and imported core modules are process-local; return only detached data.
    Do not invoke again or import the frozen core before calling. The caller exits
    the interpreter after the operation; unconfirmed proposals are not persistent.
    """
    if any(n in sys.modules for n in ("digest_session","digest_live","digest_store","digest_durable","digest_origin","digest_recovery","application_engine")):
        raise ValueError("Use a fresh interpreter before importing any core")
    if not sys.dont_write_bytecode:
        raise ValueError("Run candidate with Python -B")
    a=SimpleNamespace(workspace=Path(workspace),provider=Path(provider),reference=Path(reference),
                      fonts=None if fonts is None else Path(fonts),legacy_overlay=False)
    def invoke(root,worker):
        import digest_session as d
        import digest_live,digest_store,digest_origin,digest_durable,digest_recovery
        from application_engine import Engine
        from candidate_core import DIR, MODULES, VERSION, git_blob
        core=Path(d.__file__).resolve().parent
        modules=(d,digest_live,digest_store,digest_origin,digest_durable,digest_recovery)
        if {Path(m.__file__).name for m in modules}!=MODULES or any(Path(m.__file__).resolve().parent!=core for m in modules):
            raise ValueError("Candidate import origin")
        expected={n:git_blob((DIR/n).read_bytes()) for n in MODULES}
        def verify():
            if any(git_blob((core/n).read_bytes())!=pin for n,pin in expected.items()):
                raise ValueError("Staged candidate changed")
        verify()
        print("APPLICATION_BOOT_PASS",VERSION,platform.system(),platform.machine(),platform.python_version(),flush=True)
        try:return operation(root,Engine(worker))
        finally:verify()
    return run_b2.run(a,invoke)

def arguments(p):
    for n in ("workspace","provider","reference"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--fonts",type=Path,required=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);arguments(p)
    p.add_argument("--capabilities",action="store_true",required=True)
    a=p.parse_args()
    run(workspace=a.workspace,provider=a.provider,reference=a.reference,fonts=a.fonts,
        operation=lambda root,engine:print(json.dumps(engine.capabilities(),sort_keys=True),flush=True))
if __name__=="__main__":main()
