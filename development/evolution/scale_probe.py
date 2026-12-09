"""Isolated exploration only; never import the production consumer or write a ref."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

BASE="d0ac926449d7b5fc25cdcab097c3a8a0f8a5fb58"
TREE="0cf87d301d2566fdf806dba65c2d8960f2bca271"
SNAPSHOT="c03474f2111219fc9a6cf46559047a09f50aaaf38af7ad8b8638cfa70c5ef079"
PROVIDER="507a708ea9794ae1be118500c9c772ddd9e7f789"
ROSTER=(12,20,30,50)
def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def write_json(path,doc):
    path.write_text(json.dumps(doc,indent=2,sort_keys=True,allow_nan=False)+"\n")
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--scratch",type=Path,required=True)
    p.add_argument("--provider",type=Path,required=True)
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--n",type=int,choices=ROSTER,required=True)
    p.add_argument("--a1",action="store_true")
    p.add_argument("--index",action="store_true")
    a=p.parse_args()
    root=a.scratch.resolve(); provider=a.provider.resolve(); out=a.out.resolve()
    require(root!=Path(__file__).resolve().parents[2] and root.name=="evolution-scratch","Dedicated disposable checkout only")
    require(git(root,"rev-parse","HEAD")==BASE and git(root,"rev-parse","HEAD^{tree}")==TREE,"Scratch pin")
    require(not git(root,"status","--porcelain","--untracked-files=no"),"Dirty scratch")
    require(git(provider,"rev-parse","HEAD")==PROVIDER,"Provider pin")
    raw=a.snapshot.read_bytes(); require(len(raw)==5786 and sha(raw)==SNAPSHOT,"Public reference bytes")
    sys.path[:0]=[str(root),str(provider),str(root/"runtime")]
    from development.spathiphyllum import information_provider as I
    doc=I.validate_informational(raw,SNAPSHOT)
    # This is not a databrag-snapshot envelope: reuse only the drawing input.
    rows=list(doc["projects"])+[{"id":f"zz-evolution-lab-{i:03d}","state":"ACTIVE","collaboration":None}
                                for i in range(1,a.n-len(doc["projects"])+1)]
    metrics={k:{"value":v["value"],"mode":v["mode"]} for k,v in doc["metrics"].items()}
    metrics["PROJECTS"]["value"]=a.n
    lab={"schema":"digest-evolution-input/0.1","kind":"DERIVED_TEST_NOT_LIVE",
         "reference_sha256":SNAPSHOT,"projects":rows,"metrics":metrics}
    out.mkdir(parents=True,exist_ok=False)
    write_json(out/"input.json",lab)
    source=root/"development/spathiphyllum/snapshot_garden.py"
    original=source.read_bytes()
    marker=b"MAX_NUCLEI = 12  # bounded review capacity, not a catalog rule"
    require(original.count(marker)==1,"Capacity anchor")
    if a.n>12:
        source.write_bytes(original.replace(marker,b"MAX_NUCLEI = 50  # isolated evolution experiment"))
    result={"n":a.n,"status":"FAIL","source":"DERIVED_TEST_NOT_LIVE","baseline":BASE,
            "reference_sha256":SNAPSHOT,"capacity_only":a.n>12,"production_authorized":False,
            "artistic_acceptance":False,"stages":[]}
    start=time.monotonic()
    try:
        from development.spathiphyllum import snapshot_garden as G
        # Observability only: wrappers call original functions with identical arguments.
        def instrument(module,name):
            fn=getattr(module,name)
            def call(*args,**kwargs):
                t=time.monotonic()
                event={"stage":name,"status":"FAIL"}
                try:
                    v=fn(*args,**kwargs);event["status"]="PASS"
                    if name=="extents":result["world"]=list(v)
                    if name=="metrics":result["occupancy_last"]=v
                    return v
                finally:
                    event["seconds"]=round(time.monotonic()-t,3);result["stages"].append(event)
            setattr(module,name,call)
        if a.a1:
            import cProfile, pstats, io
            from collections import Counter
            from occupancy import packed_metrics
            old_stage=G.stage32
            def profile_stage(*args,**kwargs):
                pr=cProfile.Profile()
                value=pr.runcall(old_stage,*args,**kwargs)
                stream=io.StringIO()
                pstats.Stats(pr,stream=stream).strip_dirs().sort_stats("cumulative").print_stats(18)
                result["botanical_profile"]=stream.getvalue()
                return value
            if a.index:
                from branch_lookup import compare
                from engine.botanical import growth
                def indexed_stage(*args,**kwargs):
                    value,proof=compare(old_stage,growth,*args,**kwargs)
                    result["branch_index_comparison"]=proof
                    return value
                G.stage32=indexed_stage
            else:
                G.stage32=profile_stage
            old_metrics=G.C.metrics
            def compare_metrics(raw,n):
                t=time.monotonic(); expected=old_metrics(raw,n); old_t=time.monotonic()-t
                t=time.monotonic(); actual=packed_metrics(G.C,raw,n); new_t=time.monotonic()-t
                require(actual==expected,"Packed occupancy changed")
                root=G.C.xml(raw)
                w=int(root.get("width"))
                cells=(w//2)*int((352-int(root.get("viewBox").split()[1]))/2)
                result.setdefault("occupancy_comparisons",[]).append({
                    "world":root.get("viewBox"),"baseline_seconds":round(old_t,3),
                    "packed_seconds":round(new_t,3),"equal":True,
                    "full_canopy_stack_bytes":n*cells,
                    "packed_canopy_storage_bytes":n*((cells+7)//8),
                    "result":actual})
                return actual
            G.C.metrics=compare_metrics
            old_export=G.E.export_snapshot_svg
            def inspect_export(raw,*args,**kwargs):
                root=G.C.xml(raw)
                totals=Counter()
                for e in root.iter():
                    for k,v in e.attrib.items():
                        totals[k]+=len(v.encode())
                result["private_svg_bytes"]=len(raw)
                result["attribute_value_bytes"]=dict(totals.most_common(12))
                return old_export(raw,*args,**kwargs)
            G.E.export_snapshot_svg=inspect_export
        instrument(G,"stage32")
        for name in ("templates","plan","extents","validate_bounds","compose","check_geometry","metrics"): instrument(G.C,name)
        instrument(G.E,"export_snapshot_svg")
        svg,mapping,display,layout=G.render_doc({"synthetic":True,"policy":"EVOLUTION-LAB/1",
                                                "projects":rows,"metrics":metrics})
        require(len(mapping)==a.n and len({m["seed"] for m in mapping})==a.n,"Identity inventory")
        require(layout["scale"]==1 and layout["geometry_translation_only"],"Geometry invariant")
        require(all(m["collaboration"] is None and not m["variegation"] for m in mapping),"Unknown collaboration")
        require(layout["canopy_areas_before"]==layout["occupancy"]["areas_px"],"Clipping")
        if a.a1 and a.n in (12,20,30):
            expected={12:"e0fd038aa1522b3fbc356a59af604bb9e5f62611b55aabb86ba48ca4df3efa5e",20:"87c29252a421d328c030fd18215713931bf65073385be6b1e69e497e4c042d79",30:"4225dd5ad1118da500ddb89dbe529c4a407609e4c160d9fcfb9a5ee82752f3c0"}
            require(sha(svg)==expected[a.n],"A0 SVG byte mismatch")
            result["a0_svg_identical"]=True
        (out/"candidate.svg").write_bytes(svg)
        result.update(status="PASS",svg_sha256=sha(svg),svg_bytes=len(svg),world=layout["world"],
                      occupancy=layout["occupancy"],scale=1,mapping=mapping,display=display)
    except Exception as e:
        result.update(error=f"{type(e).__name__}: {e}",trace=traceback.format_exc(limit=5))
    finally:
        source.write_bytes(original)
        result["seconds"]=round(time.monotonic()-start,3)
        result["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        require(not git(root,"status","--porcelain","--untracked-files=no"),"Scratch restoration failed")
        write_json(out/"result.json",result)
        print(json.dumps({k:v for k,v in result.items() if k not in ("mapping","occupancy_last","trace")},sort_keys=True),flush=True)
    # An exploratory failure is a recorded measurement, not a passing renderer.
    # Infrastructure errors (before result.json) still fail the workflow.
if __name__=="__main__": main()
