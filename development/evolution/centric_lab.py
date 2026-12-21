"""Local A/B drawing adapter; no production admission or durable archive.
Copied function namespace isolates experiments from existing renderer globals.
"""
import base64,copy,hashlib,json,re,sys,types
from pathlib import Path
PIN="c03474f2111219fc9a6cf46559047a09f50aaaf38af7ad8b8638cfa70c5ef079"
LABELS=("RELEASES","COMMITS","MERGES","BUILDS","REVISIONS","TEST SESSIONS","PROJECTS","ACTIVITIES")
def need(ok,msg):
    if not ok: raise ValueError(msg)
def canon(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def reference(raw):
    need(len(raw)==5786 and sha(raw)==PIN,"Exact public reference required")
    from development.spathiphyllum import information_provider as I
    doc=I.validate_informational(raw,PIN)
    return {"reference_sha256":PIN,"kind":"DERIVED_TEST_NOT_LIVE","projects":doc["projects"],
            "metrics":{k:{"value":doc["metrics"][k]["value"],"mode":doc["metrics"][k]["mode"]} for k in LABELS}}
def validate(d):
    need(type(d) is dict and set(d)=={"reference_sha256","kind","projects","metrics"} and
         d["reference_sha256"]==PIN and d["kind"]=="DERIVED_TEST_NOT_LIVE","Lab input scope")
    rows=d["projects"]
    need(type(rows) is list and 1<=len(rows)<=30,"Lab roster 1–30 only")
    for p in rows:
        need(type(p) is dict and set(p)=={"id","state","collaboration"} and
             type(p["id"]) is str and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}",p["id"]) and
             p["state"] in ("ACTIVE","COMPLETED","HOLD") and p["collaboration"] is None,
             "Lab project: collaboration changes deferred")
    need(len({p["id"] for p in rows})==len(rows),"Duplicate identity")
    need(type(d["metrics"]) is dict and set(d["metrics"])==set(LABELS),"Counter inventory")
    for k,m in d["metrics"].items():
        need(type(m) is dict and set(m)=={"value","mode"} and m["mode"]==
             ("FULL" if k in ("PROJECTS","ACTIVITIES") else "BASELINE_ONLY"),"Counter mode fixed")
        need(m["value"] is None or type(m["value"]) is int and 0<=m["value"]<=10**9,"Counter value")
    need(d["metrics"]["PROJECTS"]["value"]==len(rows),"Project count must match roster")
    return copy.deepcopy(d)
def function_with(fn,**overrides):
    env=dict(fn.__globals__);env.update(overrides)
    f=types.FunctionType(fn.__code__,env,fn.__name__,fn.__defaults__,fn.__closure__)
    f.__kwdefaults__=fn.__kwdefaults__
    return f
def render(d, mode="A", current=None, correction=False, verified_removals=(), *, optimized=True):
    from development.spathiphyllum import snapshot_garden as G
    d=validate(d);need(mode in ("A","B") and type(correction) is bool,"Mode")
    need(mode=="B" or current is None,"A must not receive memory")
    rows={p["id"]:p for p in d["projects"]}
    d["projects"]=list(sorted(rows.values(),key=lambda p:p["id"]))
    def hold(reason,**kw):return {"status":"HOLD","reason":reason,**kw}
    order=sorted(rows);prior={}
    if mode=="B":
        if any(m["value"] is None for m in d["metrics"].values()):return hold("Missing metric; confirmed state unchanged")
        if current:
            old=current["input"];order=list(current["order"])
            removed=sorted(set(order)-set(rows))
            if removed:
                return hold("Verified removal awaits artistic policy" if set(removed)==set(verified_removals)
                            else "Missing roster identities; absence is not removal",removed=removed)
            if set(verified_removals):return hold("Removal evidence does not match missing roster")
            if canon(d)==canon(old):return {"status":"NOOP","reason":"Identical input; no evolution"}
            decreases=[k for k in LABELS if d["metrics"][k]["value"]<old["metrics"][k]["value"]]
            if decreases and not correction:return hold("Explicit correction required",decreases=decreases)
            if correction and not decreases:return hold("Correction requires a decrease")
            prior={i:tuple(current["positions"][key]) for i,key in enumerate(order)}
            order+=sorted(set(rows)-set(order))
        elif correction or verified_removals:return hold("Genesis cannot claim correction or removal")
    elif verified_removals or correction:return hold("A has no transition history")
    original_layout=function_with(G.layout,MAX_NUCLEI=30)
    def layout(projects):
        pairs={p["id"]:(p,plant) for p,plant in original_layout(projects)}
        return [pairs[key] for key in order]
    C=types.SimpleNamespace(**vars(G.C))
    if prior:
        C.plan=lambda ts:G.C.plan(ts,pinned=prior,min_pad=max(-current["world"][0],current["world"][2]-1200))
        C.extents=lambda ts,n,log:G.C.extents(ts,n,log,previous=current["world"])
    if optimized:
        from branch_lookup import render as indexed_render
        from occupancy import packed_metrics
        from engine.botanical import growth
        C.metrics=lambda raw,n:packed_metrics(G.C,raw,n)
        def stage(*args,**kwargs):
            return indexed_render(G.stage32,growth,*args,**kwargs)[0]
    else:
        stage=G.stage32
    local=function_with(G._render_doc,layout=layout,C=C,stage32=stage)
    svg,mapping,display,proof=local({"synthetic":True,"policy":"EVOLUTION-LAB/1",
                                   "projects":d["projects"],"metrics":d["metrics"]},
                                  centric=True,profile=G.E._ReviewProfile.SYNTHETIC)
    positions={m["id"]:m["position"] for m in mapping}
    seeds={m["id"]:m["seed"] for m in mapping}
    if current:
        need(all(positions[k]==current["positions"][k] and seeds[k]==current["seeds"][k]
                 for k in current["order"]),"Previous identity/position changed")
    state={"input":d,"order":order,"positions":positions,"seeds":seeds,"world":proof["world"],
           "revision":1 if current is None else current["revision"]+1}
    return {"status":"READY","mode":mode,"svg":base64.b64encode(svg).decode(),
            "svg_sha256":sha(svg),"bytes":len(svg),"state":state,"display":display,
            "occupancy":proof["occupancy"],"publication_authorized":False,
            "morphology":"neutral; no age/history inference"}
def main():
    raw=Path(sys.argv[1]).read_bytes()
    req=json.load(sys.stdin)
    original=reference(raw)
    if req["op"]=="reference":out=original
    else:out=render(req["input"],req["mode"],req.get("current"),req.get("correction",False),req.get("verified_removals",[]))
    print(json.dumps(out,allow_nan=False))
if __name__=="__main__":main()
