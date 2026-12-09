"""Two distinct runtime processes exercise real Centric and original DurableWork."""
import copy,json
from unittest.mock import patch
from pathlib import Path
import digest_session as d
import digest_store as store
import digest_recovery as recovery
import centric_session as c
from durable_centric import CentricWork,inspect_history,restore,historical_reference

def reject(fn):
    try:fn()
    except (ValueError,TypeError,KeyError,OSError):return
    raise AssertionError("Expected rejection")
def confirm(w,p):
    return w.confirm(preview_id=p["preview_id"],receipt_sha256=p["receipt_sha256"])
def first(root,worker):
    inp=worker({"op":"reference"});inp["projects"]=inp["projects"][:2];inp["metrics"]["PROJECTS"]["value"]=2
    work=root/"work";work.mkdir()
    w=CentricWork.create(work)
    p=w.preview(inp);assert p["status"]=="READY" and not (work/"live.json").exists()
    assert p["svg"]==__import__("base64").b64decode(worker({"op":"render","input":inp,"mode":"A"})["svg"])
    reject(lambda:w.confirm(preview_id="wrong",receipt_sha256=p["receipt_sha256"]))
    a=confirm(w,p);assert a["revision"]==1 and a["svg"]==p["svg"]
    r1=w.status()["archive_sha256"]
    w.checkpoint(work,root/"r1.json",expected_archive_sha256=r1)
    raw=(work/"live.json").read_bytes()
    assert w.preview(inp)["status"]=="NOOP" and raw==(work/"live.json").read_bytes()
    reject(lambda:confirm(w,p))
    x=copy.deepcopy(inp);x["projects"].append({"id":"aaa-new-lab","state":"ACTIVE","collaboration":None});x["metrics"]["PROJECTS"]["value"]=3
    q=w.preview(x);assert q["status"]=="READY" and raw==(work/"live.json").read_bytes()
    for k in a["state"]["order"]:assert q["state"]["positions"][k]==a["state"]["positions"][k] and q["state"]["seeds"][k]==a["state"]["seeds"][k]
    assert q["state"]["order"][-1]=="aaa-new-lab"
    absent=copy.deepcopy(x);absent["projects"]=absent["projects"][1:];absent["metrics"]["PROJECTS"]["value"]=2
    assert w.preview(absent)["status"]=="HOLD"
    reject(lambda:confirm(w,q));assert raw==(work/"live.json").read_bytes()
    q=w.preview(x);b=confirm(w,q);assert b["revision"]==2
    r2=w.status()["archive_sha256"];w.checkpoint(work,root/"r2.json",expected_archive_sha256=r2)
    assert w.preview(x)["status"]=="NOOP"
    # Exact current and previous without rendering, selected pins, no clobber.
    h=inspect_history([(root/"r1.json",r1),(root/"r2.json",r2)],expected_work_id=b["receipt"]["work_id"])
    assert h["revisions"]=={1:a,2:b} and not h["gaps"]
    reject(lambda:w.checkpoint(work,root/"r2.json",expected_archive_sha256=r2))
    reject(lambda:w.checkpoint(work,root/"stale.json",expected_archive_sha256=r1))
    print("B2_FIRST_PASS",r2,b["receipt"]["work_id"],flush=True)
def reopen(root,pin,work_id,worker):
    work=root/"work";raw=(work/"live.json").read_bytes()
    w=CentricWork.open(work,expected_archive_sha256=pin);b=w.current()
    assert b["receipt"]["work_id"]==work_id and b["revision"]==2 and b["state"]["revision"]==2
    assert raw==(work/"live.json").read_bytes()
    assert w.preview(b["input"])["status"]=="NOOP"
    prior=store.parse(raw)[1];assert prior["revision"]==1
    r1=d.digest((root/"r1.json").read_bytes())
    reject(lambda:CentricWork.open(work,expected_archive_sha256=r1))
    reject(lambda:restore(root/"r1.json",root/"restore",expected_sha256=r1,expected_work_id=work_id,expected_revision=2,source_retired=True))
    reject(lambda:restore(root/"r2.json",root/"restore",expected_sha256=pin,expected_work_id=work_id,expected_revision=2,source_retired=False))
    # Engine mismatch with a correctly hashed D1 session is rejected.
    doc=d.load(b["session"],expected_sha256=d.digest(b["session"]))
    bad=copy.deepcopy(doc);bad["engine"]["policy"]="different"
    badraw=d.canonical(bad);reject(lambda:d.load(badraw,expected_sha256=d.digest(badraw)))
    # A real competing confirmation exercises the existing CAS and last-good.
    other=CentricWork.open(work,expected_archive_sha256=pin)
    x=copy.deepcopy(b["input"]);x["metrics"]["COMMITS"]["value"]+=1
    y=copy.deepcopy(b["input"]);y["metrics"]["COMMITS"]["value"]+=2
    p=w.preview(x);q=other.preview(y);assert raw==(work/"live.json").read_bytes()
    winner=confirm(w,p);assert winner["revision"]==3
    last=(work/"live.json").read_bytes()
    reject(lambda:confirm(other,q))
    assert other.status()["reconciliation_required"] and last==(work/"live.json").read_bytes()
    reject(lambda:other.reconcile())
    assert last==(work/"live.json").read_bytes()
    r3=w.status()["archive_sha256"];w.checkpoint(work,root/"r3.json",expected_archive_sha256=r3)
    # Retire this test work explicitly; restore exact latest bytes to separate folder.
    del w,other
    target=root/"restore";target.mkdir()
    result=restore(root/"r3.json",target,expected_sha256=r3,expected_work_id=work_id,expected_revision=3,source_retired=True)
    assert result["changed"] and (target/"live.json").read_bytes()==last
    z=CentricWork.open(target,expected_archive_sha256=r3);assert z.current()==winner
    assert z.preview(winner["input"])["status"]=="NOOP"
    h=inspect_history([(root/"r1.json",r1),(root/"r3.json",r3)],expected_work_id=work_id)
    assert list(h["revisions"])==[1,2,3] and h["revisions"][3]==winner
    # Deliberately retain R1 and R5 only: R5 archive contains R4/R5, not R2/R3.
    # R2/R3 test backups already exist, but are not part of this selection.
    current=winner
    for revision in (4,5):
        data=copy.deepcopy(current["input"]);data["metrics"]["COMMITS"]["value"]+=1
        current=confirm(z,z.preview(data));assert current["revision"]==revision
    r5=z.status()["archive_sha256"]
    z.checkpoint(target,root/"r5.json",expected_archive_sha256=r5)
    before=(target/"live.json").read_bytes()
    with patch.object(c,"_worker",side_effect=AssertionError("History must not render")):
        sparse=inspect_history([(root/"r5.json",r5),(root/"r1.json",r1)],expected_work_id=work_id)
        assert list(sparse["revisions"])==[1,4,5] and sparse["gaps"]==[[2,3]]
        assert sparse["coverage"]=="SELECTED_ONLY_NOT_EXHAUSTIVE"
        assert not sparse["before_first_not_retained"] and sparse["revisions"][1]["revision"]==1
        tail=inspect_history([(root/"r5.json",r5)],expected_work_id=work_id)
        assert tail["before_first_not_retained"] and not tail["gaps"]
        old=historical_reference(root/"r5.json",expected_sha256=r5,expected_work_id=work_id,
                                 revision=4,expected_latest_revision=5)
        assert old["record"]==tail["revisions"][4]
        assert old["source_svg_sha256"]==d.digest(old["record"]["svg"])
        assert old["status"]=="REFERENCE_ONLY_NOT_FORK" and old["publication_authorized"] is False
        reject(lambda:historical_reference(root/"r5.json",expected_sha256=r5,expected_work_id=work_id,
                                           revision=3,expected_latest_revision=5))
        reject(lambda:historical_reference(root/"r5.json",expected_sha256=r5,expected_work_id=work_id,
                                           revision=4,expected_latest_revision=4))
        reject(lambda:inspect_history([],expected_work_id=work_id))
        reject(lambda:inspect_history([(root/"r1.json",r5)],expected_work_id=work_id))
        reject(lambda:inspect_history([(root/"r5.json",r5)],expected_work_id="0"*32))
        assert before==(target/"live.json").read_bytes()
    # Durable correction / missing / replay qualification.
    missing=copy.deepcopy(current["input"]);missing["metrics"]["COMMITS"]["value"]=None
    assert z.preview(missing)["status"]=="HOLD"
    corrected=copy.deepcopy(current["input"]);corrected["metrics"]["COMMITS"]["value"]-=1
    assert z.preview(corrected)["status"]=="HOLD"
    pending=z.preview(corrected,correction=True);assert pending["status"]=="READY"
    assert before==(target/"live.json").read_bytes()
    fixed=confirm(z,pending);assert fixed["revision"]==6
    assert fixed["state"]["positions"]==current["state"]["positions"] and fixed["state"]["seeds"]==current["state"]["seeds"]
    assert z.preview(corrected)["status"]=="NOOP"
    reject(lambda:confirm(z,pending))
    print("B2_C1_SPARSE_HISTORY_CORRECTION_PASS",flush=True)
    # F4 stateless work still uses its original D1/D2/D3 route in the overlay.
    import f2_server as f2
    libroot=root/"legacy";libroot.mkdir();lib=f2.Library(libroot)
    demo=f2.f.demo("signal-bars");pair={k:demo[k] for k in ("dataset","preset")}
    a=lib.dispatch("create",{"name":"bars",**pair})
    def args(w):return {"handle":w["handle"],**{k:w["status"][k] for k in ("live_revision","draft_revision")}}
    p=lib.dispatch("preview",{**args(a),**pair,"interpret_correction":False})
    a["status"]=p["status"]
    a=lib.dispatch("confirm",{**args(a),**{k:p["preview"][k] for k in ("preview_id","receipt_sha256")}})
    assert a["status"]["live_revision"]==1
    reject(lambda:CentricWork.open(libroot/"bars"))
    print("B2_REOPEN_RESTORE_CAS_C1_PASS",r3,flush=True)
