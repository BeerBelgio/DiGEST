"""Exact retained fork, fresh-process reopen, functional contract and legacy gates."""
import copy,unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import centric_session as c
from application_engine import Engine
from test_durable_centric import reject,confirm

def first(root,worker):
    e=Engine(worker);source=root/"restore";raw=(source/"live.json").read_bytes()
    source_id=s.parse(raw)[0]["receipt"]["work_id"]
    backup=root/"r5.json";original=backup.read_bytes();pin=d.digest(original)
    selected=s.parse(original)[1];assert selected["revision"]==4
    auth=dict(expected_sha256=pin,expected_work_id=source_id,revision=4,expected_latest_revision=5)
    dst=root/"fork";dst.mkdir()
    with patch.object(c,"_worker",side_effect=AssertionError("Fork must not render")):
        for bad in ({"expected_sha256":"0"*64},{"expected_work_id":"0"*32},{"revision":3},{"expected_latest_revision":4}):
            reject(lambda:e.historical_fork(dst,backup,**{**auth,**bad}))
        assert not any(dst.iterdir())
        f=e.historical_fork(dst,backup,**auth)
        assert f.status()["work_id"]!=source_id and f.current() is None and f.origin() is None
        reject(lambda:f.preview(selected["input"]))
        p=f.preview_fork();assert p["origin_intent"]["source"]["source_commit_id"]==selected["commit_id"]
        reject(lambda:f.confirm(preview_id=p["preview_id"],receipt_sha256="0"*64))
        assert not (dst/"live.json").exists()
        x=confirm(f,p)
        for k in ("session","svg","state","input"):assert x[k]==selected[k]
        assert x["revision"]==1 and x["state"]["revision"]==4 and x["parent_commit_id"] is None
        assert f.origin()["intent"]["source"]["source_commit_receipt_sha256"]==selected["commit_receipt_sha256"]
        assert f.origin()["intent"]["source"]["source_archive_sha256"]==pin
        assert f.origin()["intent"]["source"]["source_state_sha256"]==selected["commit_receipt"]["state_sha256"]
        assert f.origin()["intent"]["centric_fork"]=={"source_artistic_revision":4}
        assert f.origin()["first_commit_receipt"]==x["commit_receipt"]
        h=f.status()["archive_sha256"]
        f.checkpoint(root/"fork-r1.json",expected_sha256=h)
        nested=root/"nested";nested.mkdir()
        reject(lambda:e.historical_fork(nested,root/"fork-r1.json",expected_sha256=h,expected_work_id=f.status()["work_id"],revision=1,expected_latest_revision=1))
        assert not any(nested.iterdir())
        assert (source/"live.json").read_bytes()==raw and backup.read_bytes()==original
    print("HISTORICAL_FORK_FIRST_PASS",h,f.status()["work_id"],flush=True)

def reopen(root,pin,work_id,worker):
    e=Engine(worker);dst=root/"fork";source=root/"restore";src=(source/"live.json").read_bytes()
    original=(root/"r5.json").read_bytes()
    with patch.object(c,"_worker",side_effect=AssertionError("Reopen must not render")):
        f=e.open(dst,mode="centric-b",expected_sha256=pin,expected_work_id=work_id)
        other=e.open(dst,mode="centric-b",expected_sha256=pin,expected_work_id=work_id)
        a=f.current();origin=f.origin();assert a["revision"]==1 and a["state"]["revision"]==4
        assert f.preview(a["input"])["status"]=="NOOP"
        reject(lambda:e.open(dst,mode="session",expected_sha256=pin,expected_work_id=work_id))
    inp=copy.deepcopy(a["input"]);inp["metrics"]["COMMITS"]["value"]+=1
    alt=copy.deepcopy(inp);alt["metrics"]["COMMITS"]["value"]+=1
    p=f.preview(inp);q=other.preview(alt)
    b=confirm(f,p);assert b["revision"]==2 and b["state"]["revision"]==5
    assert b["state"]["positions"]==a["state"]["positions"] and b["state"]["seeds"]==a["state"]["seeds"]
    last=(dst/"live.json").read_bytes()
    reject(lambda:confirm(other,q));assert other.status()["reconciliation_required"]
    reject(lambda:other.reconcile());assert (dst/"live.json").read_bytes()==last
    inp["metrics"]["COMMITS"]["value"]+=1
    z=confirm(f,f.preview(inp));assert z["revision"]==3 and z["state"]["revision"]==6
    assert f.origin()==origin and s.parse((dst/"live.json").read_bytes())[1]["revision"]==2
    latest=f.status()["archive_sha256"];cp=root/"fork-r3.json";f.checkpoint(cp,expected_sha256=latest)
    restored=root/"fork-restored";restored.mkdir()
    with patch.object(c,"_worker",side_effect=AssertionError("Restore must not render")):
        reject(lambda:e.restore(cp,restored,mode="centric-b",expected_sha256=latest,expected_work_id=work_id,expected_revision=3,source_retired=False))
        e.restore(cp,restored,mode="centric-b",expected_sha256=latest,expected_work_id=work_id,expected_revision=3,source_retired=True)
        g=e.open(restored,mode="centric-b",expected_sha256=latest,expected_work_id=work_id)
        assert g.current()==z and g.origin()==origin and (restored/"live.json").read_bytes()==cp.read_bytes()
        h=e.history([(root/"fork-r1.json",pin),(cp,latest)],expected_work_id=work_id)
        assert list(h["revisions"])==[1,2,3] and h["revisions"][1]==a
    assert (source/"live.json").read_bytes()==src and (root/"r5.json").read_bytes()==original
    from test_digest_live import B0,SVG0
    bars=root/"common-bars";bars.mkdir();w=e.create(bars,mode="session")
    p=w.preview(B0);assert d.digest(p["svg"])==SVG0 and w.current() is None
    x=confirm(w,p);assert x["revision"]==1 and x["state"] is None
    h=w.status()["archive_sha256"];backup=root/"common-bars.json";w.checkpoint(backup,expected_sha256=h)
    assert e.open(bars,mode="session",expected_sha256=h,expected_work_id=w.status()["work_id"]).current()==x
    stateless=e.render_stateless(a["input"]);assert stateless["status"]=="READY" and "state" not in stateless
    assert not stateless["publication_authorized"]
    print("HISTORICAL_FORK_REOPEN_EVOLUTION_CAS_RESTORE_PASS",latest,flush=True)

def regressions():
    names=["test_digest_live","test_digest_store","test_digest_durable","test_digest_recovery",
           "test_digest_confirmation_contract","test_digest_origin","test_e2c_lifecycle","full_d4_gate"]
    # Fresh subprocesses must import the staged candidate, never the frozen
    # checkout through cwd or an inherited relative PYTHONPATH.
    import os,subprocess,sys
    from pathlib import Path
    core=Path(d.__file__).resolve().parent
    original=Path.cwd()
    paths=os.pathsep.join(map(str,(core,core/"runtime",core/"tests")))
    with patch.dict(os.environ,{"PYTHONPATH":paths}):
        try:
            os.chdir(core)
            probe=subprocess.check_output([sys.executable,"-B","-c",
                "import digest_session,digest_store,digest_durable,test_digest_live; "
                "from pathlib import Path; "
                "print('\\n'.join(str(Path(m.__file__).resolve()) for m in "
                "(digest_session,digest_store,digest_durable,test_digest_live)))"],text=True).splitlines()
            assert probe==[str(core/"digest_session.py"),str(core/"digest_store.py"),
                           str(core/"digest_durable.py"),str(core/"tests/test_digest_live.py")]
            print("CORE_CHILD_IMPORT_PIN_PASS",flush=True)
            suite=unittest.defaultTestLoader.loadTestsFromNames(names)
            result=unittest.TextTestRunner(verbosity=2).run(suite)
        finally:
            os.chdir(original)
    assert result.wasSuccessful() and not result.skipped
    print("CORE_TARGETED_REGRESSION_PASS",result.testsRun,flush=True)
