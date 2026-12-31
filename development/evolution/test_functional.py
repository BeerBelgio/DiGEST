"""Actual headless integration on verified staging core, no browser or publishing."""
import argparse,copy,json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
import run_application

def need(ok,msg):
    if not ok:raise AssertionError(msg)

def reject(fn):
    try:fn()
    except (ValueError,TypeError,KeyError,OSError):return
    raise AssertionError("Expected rejection")

def confirm(w,p):
    return w.confirm(preview_id=p["preview_id"],receipt_sha256=p["receipt_sha256"])

def folder(root,name):
    x=root/name;x.mkdir();return x

def fixtures():
    from test_e2b_mapping import Mapping
    f=Mapping();f.setUp();return f.view,f.p,f.studio()

def bound_data(name,level):
    from digest_ingress import metric
    from test_e2b_binding import changed
    if name=="e1":
        return {"source_instance":"functional-manual","manual_rows":[metric("activity","Activity","units",level,"MANUAL_SYNTHETIC")]}
    if name=="e2a":return {"source_instance":"functional-e2a","level":level}
    v,bars,studio=fixtures()
    return {"dataset":changed(v,level,4 if level>5 else 2),"preset":bars if name=="e2b-bars" else studio}

def first(root,e,legacy_pin,legacy_work):
    import digest_session as d
    import digest_store as s
    import centric_session as c
    from test_digest_live import S0,B0,B50,SVG0,SVG50
    from full_genesis_gate import S50,INITIAL,T50,STATE0,STATE50
    from test_e2a_binding import peak
    from application_engine import SCHEMA
    caps=e.capabilities();need(caps["schema"]==SCHEMA and len(caps["profiles"])==8 and not caps["publication_authorized"],"Capability matrix")
    # Compatibility witness written in a separate process by the original overlay.
    old=(root/"work"/"live.json").read_bytes()
    with patch.object(c,"_worker",side_effect=AssertionError("B2 reopen rendered")):
        w=e.open(root/"work",mode="centric-b",expected_sha256=legacy_pin,expected_work_id=legacy_work)
        need(w.current()==s.parse(old)[0] and old==(root/"work"/"live.json").read_bytes(),"Legacy B2 bytes")
        need(w.preview(w.current()["input"])["status"]=="NOOP","B2 replay")
    # Rejected wrong-route preview invalidates the facade token without a save.
    changed=copy.deepcopy(w.current()["input"]);changed["metrics"]["COMMITS"]["value"]+=1
    pending=w.preview(changed);need(pending["status"]=="READY","Centric preview")
    reject(lambda:w.preview_bound(source_instance="wrong"))
    reject(lambda:confirm(w,pending))
    need(old==(root/"work"/"live.json").read_bytes(),"Rejected route preserved last-good")
    print("B2_COMPATIBLE_APPLICATION_OPEN_PASS",flush=True)
    a=e.render_stateless(e.reference_input());need(a["status"]=="READY" and "state" not in a,"A autonomous")
    print("APPLICATION_A_STATELESS_PASS",flush=True)
    records={}
    def checkpoint(name,mode,w):
        p=root/(name+".json");h=w.status()["archive_sha256"];work=w.status()["work_id"]
        w.checkpoint(p,expected_sha256=h)
        need(d.digest(p.read_bytes())==h and s.parse(p.read_bytes())[0]==w.current(),"Checkpoint exact")
        records[name]={"mode":mode,"sha256":h,"work_id":work,"revision":w.current()["revision"]}
    def exact_confirm(w,p):
        reject(lambda:w.confirm(preview_id=p["preview_id"],receipt_sha256="0"*64))
        with patch.object(d,"preview",side_effect=AssertionError("Confirmation rendered")):x=confirm(w,p)
        for k in ("svg","state","input","receipt"):need(x[k]==p[k],"Exact confirmation")
        return x
    # Studio37 D1 through common application facade, actual historic SVG/state oracles.
    from xml.etree import ElementTree as ET
    namespace_before=ET._namespace_map.copy()
    w=e.create(folder(root,"studio"),mode="session")
    p=w.preview(S0);need(w.current() is None,"Preview not committed");x=exact_confirm(w,p)
    need((d.digest(x["svg"]),d.digest(d.canonical(x["state"])))==(INITIAL,STATE0),"Studio37 initial oracle")
    m=d.load(S50,expected_sha256=d.digest(S50))["mapping_session"]
    p=w.preview(d.build(m,d.make_anchor(x["input"],x["state"])));y=exact_confirm(w,p)
    need((d.digest(y["svg"]),d.digest(d.canonical(y["state"])))==(T50,STATE50),"Studio37 continuation oracle")
    checkpoint("studio","session",w)
    need(ET._namespace_map==namespace_before,"Studio37 leaked XML namespace")
    print("APPLICATION_STUDIO37_D1_PASS",flush=True)
    # Force the exact global registration that caused the previous run's failure.
    # Historical Bars byte oracle must survive it, and caller registry is restored.
    from concurrent.futures import ThreadPoolExecutor
    bars=e.create(folder(root,"bars"),mode="session")
    with patch.dict(ET._namespace_map):
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        caller_map=ET._namespace_map.copy()
        p=bars.preview(B0);need(d.digest(p["svg"])==SVG0,"Bars t0 after Studio37")
        exact_confirm(bars,p)
        p=bars.preview(B50);need(d.digest(p["svg"])==SVG50,"Bars t50 mixed namespace")
        exact_confirm(bars,p)
        need(ET._namespace_map==caller_map,"Bars changed caller registry")
        def broken(*args,**kwargs):
            ET.register_namespace("mutated","http://www.w3.org/2000/svg")
            raise ValueError("Injected rendering failure")
        with patch.object(d.mapping,"preview",side_effect=broken):
            reject(lambda:d.preview(B0,expected_sha256=d.digest(B0)))
        need(ET._namespace_map==caller_map,"Failure leaked namespace")
        def render(data):return d.preview(data,expected_sha256=d.digest(data))
        with ThreadPoolExecutor(max_workers=2) as pool:
            studio_future=pool.submit(render,S0);bars_future=pool.submit(render,B0)
            studio_result=studio_future.result();bars_result=bars_future.result()
        need(d.digest(studio_result["svg"])==INITIAL and d.digest(bars_result["svg"])==SVG0,"Concurrent mixed renderer oracle")
        need(ET._namespace_map==caller_map,"Concurrent render leaked namespace")
    need(ET._namespace_map==namespace_before,"Registry not restored")
    checkpoint("bars","session",bars)
    print("MIXED_RENDERER_NAMESPACE_EXACT_PASS",SVG0,SVG50,flush=True)
    print("APPLICATION_SIGNAL_BARS_D1_PASS",flush=True)
    # Manual E1, stateful E2a, fixed E2b for each renderer and existing fork semantics.
    for name,mode in (("e1","e1"),("e2a","e2a"),("e2b-bars","e2b"),("e2b-studio","e2b")):
        options={}
        initial=bound_data(name,5);advance=bound_data(name,22)
        if mode=="e2b":
            options={"preset":initial["preset"],"source_instance":initial["dataset"]["source"]["instance"]}
            from digest_stateful_binding import template
            anchor=template()["anchor"] if name=="e2b-studio" else None
            report,draft=e.compile_mapping(initial["dataset"],initial["preset"],anchor=anchor)
            need(report["status"]=="READY" and draft is not None,"Mapping compilation")
        w=e.create(folder(root,name),mode=mode,**options)
        reject(lambda:w.preview(B0))
        p=w.preview_bound(**initial)
        if mode=="e2b":need(p["receipt"]["d1_receipt"]["session_sha256"]==d.digest(draft),"Mapping plan/session")
        x=exact_confirm(w,p)
        p=w.preview_bound(**advance);y=exact_confirm(w,p)
        if name in ("e2a","e2b-studio"):need((peak(x),peak(y))==(5,22),"Artistic continuity")
        else:need(x["state"] is None and y["state"] is None,"Stateless bound profile")
        checkpoint(name,mode,w)
        source=root/(name+".json");source_raw=source.read_bytes()
        auth=dict(mode=mode,expected_sha256=records[name]["sha256"],expected_work_id=records[name]["work_id"],revision=1,expected_latest_revision=2)
        dst=folder(root,name+"-fork")
        reject(lambda:e.historical_fork(dst,source,**{**auth,"expected_work_id":"0"*32}))
        f=e.historical_fork(dst,source,**auth)
        reject(lambda:f.preview_bound(**advance))
        # E1's existing draft preview renders Signal Bars; E2a/E2c must not render.
        if mode=="e1":p=f.preview_fork()
        else:
            with patch.object(d,"preview",side_effect=AssertionError("Historical preview rendered")):p=f.preview_fork()
        z=exact_confirm(f,p)
        need(z["revision"]==1 and z["receipt"]["work_id"]!=x["receipt"]["work_id"],"Fork identity")
        for k in ("session","svg","state","input"):need(z[k]==x[k],"Historical artifact "+k)
        need(source.read_bytes()==source_raw and (root/name/"live.json").read_bytes()==source_raw,"Fork source unchanged")
        checkpoint(name+"-fork",mode,f)
        print("APPLICATION_BOUND_FORK_PASS",name,flush=True)
    # Store only test evidence, not application catalog; independently passed digest on reopen.
    raw=d.canonical(records);(root/"qualification.json").write_bytes(raw)
    print("FUNCTIONAL_FIRST_PASS",d.digest(raw),flush=True)

def reopen(root,e,manifest_pin):
    import digest_session as d
    import digest_store as s
    from test_e2a_binding import peak
    raw=(root/"qualification.json").read_bytes();need(d.digest(raw)==manifest_pin,"Independent qualification pin")
    rows=json.loads(raw)
    for name,rec in rows.items():
        path=root/name;cp=root/(name+".json");original=cp.read_bytes()
        pin=rec["sha256"];wid=rec["work_id"];mode=rec["mode"]
        with patch.object(d,"preview",side_effect=AssertionError("Reopen/restore rendered")):
            reject(lambda:e.open(path,mode="centric-b",expected_sha256=pin,expected_work_id=wid))
            reject(lambda:e.open(path,mode=mode,expected_sha256="0"*64,expected_work_id=wid))
            w=e.open(path,mode=mode,expected_sha256=pin,expected_work_id=wid)
            x=w.current();need(x==s.parse(original)[0] and (path/"live.json").read_bytes()==original,"Reopen exact")
            retired=root/(name+"-retired");path.rename(retired);dst=folder(root,name+"-restored")
            reject(lambda:e.restore(cp,dst,mode=mode,expected_sha256=pin,expected_work_id=wid,expected_revision=rec["revision"],source_retired=False))
            e.restore(cp,dst,mode=mode,expected_sha256=pin,expected_work_id=wid,expected_revision=rec["revision"],source_retired=True)
            w=e.open(dst,mode=mode,expected_sha256=pin,expected_work_id=wid)
            need(w.current()==x and (dst/"live.json").read_bytes()==original and w.origin()==s.parse_envelope(original)[2],"Restore exact")
        if name.endswith("-fork"):
            original_name=name[:-5]
            before=w.origin()
            p=w.preview_bound(**bound_data(original_name,25));y=confirm(w,p)
            need(y["revision"]==2 and w.origin()==before,"Fork subsequent evolution")
            if original_name in ("e2a","e2b-studio"):need(peak(y)==25,"Inherited artistic progression")
            src=root/(original_name+"-retired")/"live.json"
            need(src.read_bytes()==(root/(original_name+".json")).read_bytes(),"Source after fork evolution")
        need((retired/"live.json").read_bytes()==original and cp.read_bytes()==original,"Independent archive preservation")
        print("APPLICATION_REOPEN_RESTORE_PASS",name,flush=True)
    print("FUNCTIONAL_REOPEN_PASS",len(rows),flush=True)

def regressions():
    import digest_session as d
    # Missing suites from accepted 139; original tests remain untouched.
    names=["test_digest_session","test_d4_lifecycle","test_digest_retention",
           "test_e2a_binding","test_e2a_continuity","test_e2b_mapping","test_e2b_binding"]
    core=Path(d.__file__).resolve().parent;cwd=Path.cwd()
    paths=os.pathsep.join(map(str,(core,core/"runtime",core/"tests")))
    with patch.dict(os.environ,{"PYTHONPATH":paths}):
        try:
            os.chdir(core)
            suite=unittest.defaultTestLoader.loadTestsFromNames(names)
            result=unittest.TextTestRunner(verbosity=2).run(suite)
        finally:os.chdir(cwd)
    need(result.wasSuccessful() and not result.skipped,"Functional gap regressions")
    print("FUNCTIONAL_GAP_REGRESSIONS_PASS",result.testsRun,flush=True)

def main():
    p=argparse.ArgumentParser();run_application.arguments(p)
    p.add_argument("--phase",choices=("first","reopen"),required=True)
    p.add_argument("--legacy-pin");p.add_argument("--legacy-work");p.add_argument("--manifest-pin")
    a=p.parse_args()
    def operation(root,e):
        if a.phase=="first":
            need(a.legacy_pin and a.legacy_work,"Legacy authority")
            first(root,e,a.legacy_pin,a.legacy_work)
        else:
            need(a.manifest_pin,"Independent manifest pin")
            reopen(root,e,a.manifest_pin);regressions()
    run_application.run(workspace=a.workspace,provider=a.provider,reference=a.reference,fonts=a.fonts,operation=operation)
if __name__=="__main__":main()
