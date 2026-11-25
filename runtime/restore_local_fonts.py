"""Restore exact local fonts from the owner's PREVIEWS.zip; no networking."""
from pathlib import Path
import argparse,zipfile,json,hashlib
p=argparse.ArgumentParser();p.add_argument("archive",type=Path);a=p.parse_args()
root=Path(__file__).resolve().parent/"resources/assets/fonts/m-plus-rounded-1c"
m=json.loads((root/"manifest.json").read_bytes());data={}
with zipfile.ZipFile(a.archive) as z:
 for name,info in m["files"].items():
  if not name.endswith(".woff2"):continue
  path="PREVIEWS/development-garden/assets/fonts/m-plus-rounded-1c/"+name
  if z.namelist().count(path)!=1 or z.getinfo(path).file_size!=info["bytes"]:raise ValueError("Missing/duplicate/size mismatch: "+name)
  b=z.read(path)
  if hashlib.sha256(b).hexdigest()!=info["sha256"] or hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()!=info["git_blob"]:raise ValueError("Hash mismatch: "+name)
  if (root/name).exists() and (root/name).read_bytes()!=b:raise ValueError("Refusing overwrite: "+name)
  data[name]=b
 for name,b in data.items():
  if not (root/name).exists():(root/name).write_bytes(b)
print(f"{len(data)} local original fonts verified; no network used")
