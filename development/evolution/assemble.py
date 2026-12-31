"""Build the offline gallery from actual measured case files, not mock images."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import urllib.request
out=Path(sys.argv[1]); cases=Path(sys.argv[2])
out.mkdir(exist_ok=False)
shutil.copyfile(Path(__file__).with_name("workbench.html"),out/"index.html")
entries=[]
for n in (12,20,30,50):
    src=cases/f"evolution-n{n}"
    if not (src/"result.json").is_file():
        entries.append({"n":n,"status":"NOT_RUN","source":"DERIVED_TEST_NOT_LIVE"})
        continue
    dst=out/f"n{n}";dst.mkdir()
    r=json.loads((src/"result.json").read_text())
    assert r["n"]==n and r["source"]=="DERIVED_TEST_NOT_LIVE"
    shutil.copyfile(src/"result.json",dst/"result.json")
    shutil.copyfile(src/"input.json",dst/"input.json")
    r["input_url"]=f"n{n}/input.json"
    if r["status"]=="PASS":
        svg=(src/"candidate.svg").read_bytes()
        assert len(svg)==r["svg_bytes"] and hashlib.sha256(svg).hexdigest()==r["svg_sha256"]
        (dst/"candidate.svg").write_bytes(svg);r["svg_url"]=f"n{n}/candidate.svg"
    entries.append(r)
# Public reference is not a new render. A failed transfer remains explicit.
ref={"n":10,"status":"REFERENCE_UNAVAILABLE","source":"PUBLIC_ACCEPTED_REFERENCE"}
url="https://raw.githubusercontent.com/BeerBelgio/BeerBelgio/a5fdf5efb481cafb630a893384ae0e2f883727a7/assets/development-garden.svg"
try:
    with urllib.request.urlopen(url,timeout=30) as f: svg=f.read(1060784)
    assert len(svg)==1060783 and hashlib.sha256(svg).hexdigest()=="dadfd84b1931dd55ac22aa423299ce627bbfbb36837ed27d4f2af3b0b8cb7309"
    (out/"reference.svg").write_bytes(svg)
    ref.update(status="REFERENCE",svg_url="reference.svg",svg_bytes=len(svg),world=[-100,0,1300,530])
except Exception as e: ref["error"]=str(e)
# Avoid guessing the reference world: read its actual viewBox if available.
if ref["status"]=="REFERENCE":
    import xml.etree.ElementTree as ET
    x,y,w,h=map(int,ET.fromstring(svg).get("viewBox").split())
    ref["world"]=[x,y,x+w,y+h]
(out/"cases.js").write_text("window.EVOLUTION_CASES = "+json.dumps([ref]+entries,ensure_ascii=True)+";\n")
(out/"results.json").write_text(json.dumps([ref]+entries,indent=2,sort_keys=True)+"\n")
print("GALLERY",[(e["n"],e["status"]) for e in [ref]+entries])
