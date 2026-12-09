"""Explicit versioned replacements in verified disposable F4 copy, never text patches."""
import hashlib,json,shutil,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
DIR=HERE/"core_candidate"
ROOT=HERE.parents[1]
VERSION="0.13.1-evolution-candidate.1"
MODULES={"digest_session.py","digest_live.py","digest_store.py","digest_origin.py","digest_durable.py","digest_recovery.py"}

def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def stage(core):
    manifest=json.loads((DIR/"VERSION.json").read_text())
    if manifest["version"]!=VERSION or set(manifest["modules"])!=MODULES:
        raise ValueError("Candidate inventory mismatch")
    if set(x.name for x in DIR.iterdir())!=MODULES|{"VERSION.json"}:
        raise ValueError("Unexpected candidate files")
    core=Path(core)
    for name,pin in manifest["modules"].items():
        data=(DIR/name).read_bytes()
        expected=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD:"+str((DIR/name).relative_to(ROOT))],text=True).strip()
        if git_blob(data)!=expected or git_blob((core/name).read_bytes())!=pin:
            raise ValueError("Candidate source pin mismatch: "+name)
        compile(data,str(DIR/name),"exec")
    for name in sorted(MODULES):
        shutil.copyfile(DIR/name,core/name)
    return VERSION
