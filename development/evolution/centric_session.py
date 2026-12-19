"""Explicit D1 Centric B extension for a temporary F4 core copy.
No E2b impersonation. The existing D1 receipt and D3 archive stay in use.
"""
import base64,copy,hashlib
from pathlib import Path
import centric_lab as L

RENDERER="centric-evolution-b"
ANCHOR="centric-evolution-checkpoint/0.1"
BASE="d0ac926449d7b5fc25cdcab097c3a8a0f8a5fb58"
_worker=None
def configure(worker):
    global _worker
    if _worker is not None:raise ValueError("Adapter already configured")
    _worker=worker
def core():
    import digest_session as d
    return d
def engine():
    here=Path(__file__).resolve().parent
    paths=("centric_session.py","centric_lab.py","branch_lookup.py","occupancy.py","durable_overlay.py")
    return {"renderer":RENDERER,"input_schema":"digest-evolution-input/0.1",
            "state_schema":"centric-evolution-state/0.1",
            "policy":"CENTRIC_B_NEUTRAL_PINNED_PREFIX/1","baseline_commit":BASE,
            "source_hashes":{p:hashlib.sha256((here/p).read_bytes()).hexdigest() for p in paths}}
def exact(obj,keys):L.need(type(obj) is dict and set(obj)==set(keys.split()),"Centric fields")
def valid_input(x):
    v=L.validate(x)
    v["projects"].sort(key=lambda p:p["id"])
    L.need(v==x,"Canonical Centric roster order")
    L.need(all(m["value"] is not None for m in v["metrics"].values()),"Missing metric HOLD")
    return v
def check_state(inp,state):
    inp=valid_input(inp)
    exact(state,"input order positions seeds world revision")
    L.need(state["input"]==inp,"State input mismatch")
    ids={p["id"] for p in inp["projects"]}
    order=state["order"];pos=state["positions"];seeds=state["seeds"];w=state["world"]
    L.need(type(order) is list and all(type(k) is str for k in order) and len(order)==len(ids) and set(order)==ids,"State identity order")
    L.need(type(pos) is dict and type(seeds) is dict and set(pos)==set(seeds)==ids,"State identity inventory")
    L.need(type(state["revision"]) is int and state["revision"]>0,"State revision")
    L.need(type(w) is list and len(w)==4 and all(type(x) is int and abs(x)<=20000 for x in w)
           and w[0]<=0 and w[2]>=1200 and w[1]<=0 and w[3]>=530 and -w[0]==w[2]-1200,"State world")
    for k in order:
        seed=int.from_bytes(hashlib.sha256(("fc08-snapshot/"+k).encode()).digest()[:6],"big")
        xy=pos[k]
        L.need(type(seeds[k]) is int and seeds[k]==seed and type(xy) is list and len(xy)==2 and
               all(type(z) in (int,float) and z==int(z) for z in xy) and xy[1]==352+seed%7-3 and
               (xy[0]-805)%2==0 and w[0]<=xy[0]<=w[2],"State identity/position")
    L.need(len(set(seeds.values()))==len(ids) and pos[order[0]][0]==805,"State genesis")
    return state
def make_anchor(inp,state):
    d=core();check_state(inp,state)
    return {"kind":ANCHOR,"input":copy.deepcopy(inp),"state":copy.deepcopy(state),
            "input_sha256":d.digest(d.canonical(inp)),"state_sha256":d.digest(d.canonical(state))}
def check_anchor(a):
    if a=={"kind":"none"}:return None
    exact(a,"kind input state input_sha256 state_sha256")
    L.need(a==make_anchor(a["input"],a["state"]),"Anchor mismatch")
    return a["state"]
def mapping_session(inp,correction=False):
    inp=L.validate(inp);inp["projects"].sort(key=lambda p:p["id"])
    return {"dataset":inp,"preset":{"renderer":RENDERER},"timeline":{"correction":correction}}
def transition(s,a):
    exact(s,"dataset preset timeline");L.need(s["preset"]=={"renderer":RENDERER},"Centric preset")
    exact(s["timeline"],"correction");correction=s["timeline"]["correction"]
    L.need(type(correction) is bool,"Explicit correction")
    inp=valid_input(s["dataset"]);old=check_anchor(a)
    if old is None:
        L.need(not correction,"Genesis correction forbidden")
    else:
        L.need(set(old["order"])<={p["id"] for p in inp["projects"]},"Missing identities HOLD")
        L.need(inp!=old["input"],"NOOP identical input")
        decreases=any(inp["metrics"][k]["value"]<old["input"]["metrics"][k]["value"] for k in L.LABELS)
        L.need(decreases==correction,"Explicit correction required only for a decrease")
    return inp,old,correction
def build(s,a):
    d=core();a={"kind":"none"} if a is None else a
    transition(s,a)
    raw=d.canonical({"schema":d.SCHEMA,"engine":engine(),"anchor":a,"mapping_session":s,
                     "components":d.components(s,a),"publication_authorized":False})
    L.need(0<len(raw)<=d.MAX_BYTES,"Session budget")
    return raw
def load(raw,doc):
    d=core();exact(doc,"schema engine anchor mapping_session components publication_authorized")
    L.need(doc["schema"]==d.SCHEMA and doc["engine"]==engine() and doc["publication_authorized"] is False,"Incompatible Centric engine")
    transition(doc["mapping_session"],doc["anchor"])
    L.need(doc["components"]==d.components(doc["mapping_session"],doc["anchor"]) and d.canonical(doc)==raw,"Session components")
    return doc
def plan(doc,raw):
    d=core();inp,old,_=transition(doc["mapping_session"],doc["anchor"])
    return {"input":inp,"previous":old,"receipt":{"schema":"digest-lab-render-plan/0.1",
            "session_sha256":d.digest(raw),"anchor_sha256":d.digest(d.canonical(doc["anchor"])),
            "input_sha256":d.digest(d.canonical(inp)),
            "previous_state_sha256":None if old is None else d.digest(d.canonical(old)),
            "renderer":RENDERER,"publication_authorized":False}}
def check_result(doc,state):
    inp,old,_=transition(doc["mapping_session"],doc["anchor"]);check_state(inp,state)
    if old is None:
        L.need(state["revision"]==1 and state["order"]==sorted(state["order"]),"Genesis order/revision")
    else:
        order=old["order"]+sorted(set(state["order"])-set(old["order"]))
        L.need(state["revision"]==old["revision"]+1 and state["order"]==order,"State successor")
        L.need(all(state["positions"][k]==old["positions"][k] and state["seeds"][k]==old["seeds"][k] for k in old["order"]),"Moved prior identity")
        w,p=state["world"],old["world"];L.need(w[0]<=p[0] and w[1]<=p[1] and w[2]>=p[2] and w[3]>=p[3],"World contracted")
def preview(doc,raw):
    d=core();inp,old,correction=transition(doc["mapping_session"],doc["anchor"])
    L.need(_worker is not None,"Centric worker not configured")
    r=_worker({"op":"render","input":inp,"mode":"B","current":old,"correction":correction,"verified_removals":[]})
    L.need(r["status"]=="READY" and r["mode"]=="B" and r["publication_authorized"] is False,"Centric preview refused")
    svg=base64.b64decode(r["svg"],validate=True);state=r["state"];check_result(doc,state)
    L.need(0<len(svg)<=6000000 and len(svg)==r["bytes"] and d.digest(svg)==r["svg_sha256"],"SVG digest/budget")
    receipt={**plan(doc,raw)["receipt"],"schema":"digest-lab-preview/0.1",
             "mapping_session_sha256":d.digest(d.canonical(doc["mapping_session"])),
             "svg_sha256":d.digest(svg),"state_sha256":d.digest(d.canonical(state))}
    return {"svg":svg,"state":state,"receipt":receipt}
