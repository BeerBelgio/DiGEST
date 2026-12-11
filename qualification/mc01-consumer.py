"""MC01-C synthetic consumer qualification only. No acquisition, authority, publication or remote writes."""
from copy import deepcopy
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from lxml import etree as ET
from fontTools.pens.svgPathPen import SVGPathPen
from memory import Blocked
from operational_snapshot import decode
from recovery_operational import validate_snapshot
from snapshot_provider import encode
from development.spathiphyllum import snapshot_garden as G
from development.spathiphyllum.recovery_consumer import receive, artistic_input

DG = "f55273913da028ba6ca73cf6c4097ddd21c66b1c"
DB = "06ddb075644195823f93f37c3c9fa23409a9543b"
SOURCE = "b2fdc7add95b90109bfd9cad81454907b349082a"
LIVE_ARTISTIC = "820d7e6813a9fff6fa7096ebe6585d7204eaab45b125114605b5fd4477f61db4"
FILES = {
    "MANIFEST.json": "dbfdcc8426994f890e35768a7e81bcbd9aa5ac8b",
    "MC-C00-frozen.json": "569ed08ad7895af1eaca0325b1fc73f2bf8e0f56",
    "MC-C01-zero-all.json": "fa970c9329ec8693e81ad40c8a087b7092e1a18e",
    "MC-C02-partial.json": "3e7cb6f3d454766e185c1fded4bf8ca64c6880eb",
    "MC-C03-increments.json": "a281606332e791c8c5f33ddefb96e3a9f75ffb75",
    "MC-C06-nonartistic.json": "e4694f00f08d25d043383699505f12f4b4b4f92e",
    "MC-C07-high.json": "f5e0f11b7846184207acd23e3b1ebcc229bda612",
    "MC-C07-invalid.json": "1b1cbdcf9885baa5578a7e8118c4cd0aad250668",
}
NAMES = ["MC-C00-frozen.json","MC-C01-zero-all.json","MC-C02-partial.json",
         "MC-C03-increments.json","MC-C06-nonartistic.json","MC-C07-high.json","MC-C07-invalid.json"]
LABELS = ("RELEASES","COMMITS","MERGES","BUILDS","REVISIONS","TEST SESSIONS","PROJECTS","ACTIVITIES")
EXPECTED = {
    NAMES[0]: ("19 F","1370 F","127","201 F","27 F","33 F","10","8"),
    NAMES[1]: ("19","1370","127","201","27","33","10","8"),
    NAMES[2]: ("19","1370","127","201 F","27 F","33 F","10","8"),
    NAMES[3]: ("20","1373","127","203","28","34","10","8"),
    NAMES[4]: ("20","1373","127","203","28","34","10","8"),
    NAMES[5]: ("20","10000","127","203","28","34","10","8"),
}
NS = "{http://www.w3.org/2000/svg}"
def sha(raw): return sha256(raw).hexdigest()
def blob(raw): return sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def xml(raw): return ET.fromstring(raw, parser=ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
def canon(node): return ET.tostring(node, method="c14n")
def reject(fn, reason):
    try:
        fn()
    except Blocked as e:
        assert reason in str(e), (reason,str(e))
        return str(e)
    raise AssertionError("Unexpected admission: "+reason)

def raw_input(directory, name):
    raw=(directory/name).read_bytes()
    assert blob(raw)==FILES[name], name+" blob mismatch"
    return raw

def paths(font, value):
    cmap=font.getBestCmap()
    glyphs=font.getGlyphSet()
    out=[]
    for char in value:
        glyph=cmap[ord(char)]
        pen=SVGPathPen(glyphs)
        glyphs[glyph].draw(pen)
        out.append((pen.getCommands(), font["hmtx"].metrics[glyph][0]))
    return out

def panel(root, fonts):
    marker=[d for d,_ in paths(fonts[700],"RELEASES") if d]
    candidates=[g for g in root.iter(NS+"g") if len(g)==17 and
                all(x.tag==NS+"g" for x in g) and
                [x.get("d") for x in g[0]]==marker]
    assert len(candidates)==1, "unique outlined panel"
    return candidates[0]

def check_svg(svg, expected, fonts):
    root=xml(svg)
    assert root.find(NS+"title").text=="Spatophillium Snapshot - synthetic review"
    assert not root.xpath(".//*[local-name()='text' or local-name()='script']")
    assert len(svg)<4*1024*1024
    desc=root.find(NS+"desc").text
    expected_desc="Spatophillium Snapshot; synthetic review; "+"; ".join(f"{label}: {value}" for label,value in zip(LABELS,expected))+". F = frozen baseline; N/A = unavailable. Neutral procedural morphology, not observed age."
    assert desc==expected_desc, (desc,expected_desc)
    p=panel(root,fonts)
    widths={}
    f=fonts[800]
    units=f["head"].unitsPerEm
    for i,(label,value) in enumerate(zip(LABELS,expected)):
        assert [x.get("d") for x in p[2*i]]==[d for d,_ in paths(fonts[700],label) if d], label
        glyphs=paths(f,value)
        size=min(34.4,112*units/sum(w for _,w in glyphs))
        scale=size/units
        x=(39,166)[i%2]
        y=(163,236,310,404)[i//2]
        wanted=[]
        for d,w in glyphs:
            if d:
                wanted.append((d,f"translate({x:.3f} {y:.3f}) scale({scale:.7f} {-scale:.7f})"))
            x+=w*scale
        got=[(el.get("d"),el.get("transform")) for el in p[2*i+1]]
        assert got==wanted, (label,value,got,wanted)
        width=x-(39,166)[i%2]
        assert width<=112.000001, (label,width)
        widths[label]={"advance":round(width,6),"font_size":round(size,6),"glyph_paths":len(got)}
    return root,widths

def structural(before, after, before_values, after_values, fonts):
    a=xml(before); b=xml(after)
    ap=panel(a,fonts); bp=panel(b,fonts)
    changed=[]
    for i,(old,new) in enumerate(zip(before_values,after_values)):
        if old!=new:
            assert canon(ap[2*i+1])!=canon(bp[2*i+1]), LABELS[i]
            bp.replace(bp[2*i+1],deepcopy(ap[2*i+1]))
            changed.append(LABELS[i])
    b.find(NS+"desc").text=a.find(NS+"desc").text
    assert canon(a)==canon(b), "non-panel structural change"
    return changed,sha(canon(a))

def independent(directory, output):
    raw=raw_input(directory,NAMES[3])
    svg,_,_,_=G.render_doc(decode(raw,sha(raw)))
    output.write_bytes(svg)

def main(directory,out):
    out.mkdir(exist_ok=False)
    manifest=json.loads(raw_input(directory,"MANIFEST.json"))
    assert manifest["schema"]=="mc01-consumer-fixture-plan/1"
    assert manifest["synthetic"] is True and manifest["publication_authorized"] is False
    assert manifest["source_checkpoint"]==SOURCE
    assert set(manifest["cases"])=={f"MC-C{i:02}" for i in range(1,8)}
    expected_inputs=((NAMES[0],NAMES[1]),(NAMES[0],NAMES[2]),(NAMES[1],NAMES[3]),
                     (NAMES[0],NAMES[3]),(NAMES[3],NAMES[3]),(NAMES[3],NAMES[3],NAMES[4]),
                     (NAMES[3],NAMES[5],NAMES[6],NAMES[1]))
    for (case,info),names in zip(sorted(manifest["cases"].items()),expected_inputs):
        assert tuple(info["inputs"])==names and info["oracle"]
    raw={n:raw_input(directory,n) for n in NAMES}
    doc={n:decode(raw[n],sha(raw[n])) for n in NAMES[:-1]}
    for n in NAMES:
        reject(lambda n=n:validate_snapshot(raw[n],sha(raw[n])),"snapshot policy")
    reject(lambda:decode(raw[NAMES[6]],sha(raw[NAMES[6]])),"delta")
    assert sha(encode(artistic_input(doc[NAMES[0]])))==LIVE_ARTISTIC, "fixture baseline artistic binding"
    assert all(x["projects"]==doc[NAMES[0]]["projects"] for x in doc.values())
    assert len(doc[NAMES[0]]["projects"])==10
    print("SYNTHETIC CONTRACT PASS / PRODUCTION REJECTION 7/7 / LIVE ARTISTIC INPUT BINDING PASS",flush=True)
    report={"scope":"SYNTHETIC_ONLY","publication_authorized":False,"digest":DG,"provider":DB,
            "source_checkpoint":SOURCE,"manifest_sha256":sha(raw_input(directory,"MANIFEST.json")),
            "fixtures":{n:{"git_blob":FILES[n],"sha256":sha(raw[n])} for n in NAMES},
            "live_artistic_input_sha256":LIVE_ARTISTIC,"cases":{},"renders":{}}
    fonts=G.E._legacy_vectorizer().load_fonts()
    observations={}
    calls=[]
    def render(d):
        result=G.render_doc(d)
        calls.append(result)
        return result
    def accept(n, last=None, expected="RENDERED"):
        before=len(calls)
        status,result=receive(raw[n],sha(raw[n]),DB,last_good=last,last_good_pin=last.pin if last else None,renderer=render)
        assert status==expected,(n,status,expected)
        assert len(calls)-before==(1 if status=="RENDERED" else 0)
        if status=="RENDERED":
            svg,mapping,display,evidence=calls[-1]
            assert svg==result.svg
            assert tuple(display[k] for k in LABELS)==EXPECTED[n]
            root,widths=check_svg(svg,EXPECTED[n],fonts)
            assert len(mapping)==10 and len({m["seed"] for m in mapping})==10
            assert all(m["observed"] is None and m["cycles"] is None and m["maturity"] is None for m in mapping)
            assert evidence["scale"]==1 and evidence["geometry_translation_only"]
            assert evidence["canopy_areas_before"]==evidence["occupancy"]["areas_px"]
            observations[n]=(mapping,evidence)
            (out/(n.removesuffix(".json")+".svg")).write_bytes(svg)
            report["renders"][n]={"svg_sha256":sha(svg),"bytes":len(svg),"world":evidence["world"],
                                  "mapping_sha256":sha(encode(mapping)),"layout_sha256":sha(encode(evidence)),
                                  "display":display,"typography":widths}
            print("RENDER",n,sha(svg),len(svg),evidence["world"],flush=True)
        return result
    def done(case,**data):
        report["cases"][case]={"status":"PASS",**data}
        print(case,"PASS",json.dumps(data,sort_keys=True),flush=True)
    a=accept(NAMES[0])
    z=accept(NAMES[1],a)
    done("MC-C01",status_consumer="RENDERED",zero_deltas=5,changed=structural(a.svg,z.svg,EXPECTED[NAMES[0]],EXPECTED[NAMES[1]],fonts)[0])
    p=accept(NAMES[2],a)
    done("MC-C02",status_consumer="RENDERED",changed=structural(a.svg,p.svg,EXPECTED[NAMES[0]],EXPECTED[NAMES[2]],fonts)[0])
    inc=accept(NAMES[3],z)
    done("MC-C03",status_consumer="RENDERED",render_calls=1,display=dict(zip(LABELS,EXPECTED[NAMES[3]])))
    for n in (NAMES[1],NAMES[2],NAMES[3]):
        assert observations[n]==observations[NAMES[0]], "mapping or layout change"
    changed,norm=structural(a.svg,inc.svg,EXPECTED[NAMES[0]],EXPECTED[NAMES[3]],fonts)
    assert changed==["RELEASES","COMMITS","BUILDS","REVISIONS","TEST SESSIONS"]
    done("MC-C04",nuclei=10,changed=changed,normalized_tree_sha256=norm,
         mapping_sha256=report["renders"][NAMES[0]]["mapping_sha256"],
         layout_sha256=report["renders"][NAMES[0]]["layout_sha256"])
    other=out/"MC-C05-independent.svg"
    subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(directory),str(other),"independent"],check=True)
    assert other.read_bytes()==inc.svg
    done("MC-C05",independent_process=True,svg_sha256=sha(inc.svg))
    prior=inc
    replay=accept(NAMES[3],prior,"REPLAY")
    assert replay==prior
    noop=accept(NAMES[4],prior,"ARTISTIC_NOOP")
    assert noop.svg==prior.svg
    before=json.loads(prior.receipt); after=json.loads(noop.receipt)
    assert after["represented"]==before["represented"] and after["processed"]!=before["processed"]
    assert after["processed"]["snapshot_sha256"]==sha(raw[NAMES[4]])
    assert after["artistic_sha256"]==before["artistic_sha256"]
    done("MC-C06",replay="REPLAY",metadata="ARTISTIC_NOOP",render_calls=0,svg_sha256=sha(noop.svg))
    hi=accept(NAMES[5],prior)
    assert observations[NAMES[5]]==observations[NAMES[0]]
    structural(prior.svg,hi.svg,EXPECTED[NAMES[3]],EXPECTED[NAMES[5]],fonts)
    before_calls=len(calls); prior_bytes=(prior.receipt,prior.svg,prior.pin)
    invalid=reject(lambda:accept(NAMES[6],prior),"delta")
    stale=reject(lambda:accept(NAMES[1],prior),"stale")
    assert len(calls)==before_calls and prior_bytes==(prior.receipt,prior.svg,prior.pin)
    done("MC-C07",display="10000",typography=report["renders"][NAMES[5]]["typography"]["COMMITS"],
         invalid=invalid,stale=stale,last_good_preserved=True)
    assert len(calls)==5
    report["renderer_calls"]=len(calls)+1
    (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("MC01_REPORT",json.dumps(report,sort_keys=True),flush=True)
    print("MC01-C SYNTHETIC QUALIFICATION 7/7 PASS / NO PUBLICATION",flush=True)

if __name__=="__main__":
    directory=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve()
    if len(sys.argv)==4 and sys.argv[3]=="independent":
        independent(directory,out)
    else:
        assert len(sys.argv)==3
        main(directory,out)
