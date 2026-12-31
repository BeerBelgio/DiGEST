"""Centric B over the existing DurableWork / D3 recovery contract.
All API use is explicit. No publication, autosave, automatic restore or fork.
"""
import copy
from threading import RLock
from pathlib import Path
import digest_session as d
import digest_store as s
import digest_recovery as r
from digest_durable import DurableWork
import centric_session as c
import centric_lab as L

def rev(w):
    st=w.status();return {k:st[k] for k in ("live_revision","draft_revision")}
def check_record(x):
    L.need(x is not None,"No confirmed revision")
    doc=d.load(x["session"],expected_sha256=d.digest(x["session"]))
    L.need(doc["engine"]==c.engine(),"Incompatible Centric archive")
    return x
class CentricWork:
    def __init__(self,w):
        self.w=w;self.pending=None;self._lock=RLock()
    @classmethod
    def create(cls,directory):return cls(DurableWork.create_genesis(directory))
    @classmethod
    def create_fork(cls,directory,path,*,expected_sha256,expected_work_id,revision,expected_latest_revision):
        raw=r.read_backup(path,expected_sha256=expected_sha256)
        return cls(DurableWork.create_centric_fork(directory,raw,expected_sha256=expected_sha256,
                    expected_work_id=expected_work_id,revision=revision,expected_latest_revision=expected_latest_revision))
    def origin(self):return self.w.origin()
    def origin_intent(self):return self.w.origin_intent()
    def preview_fork(self):
        with self._lock:
            self.pending=None
            intent=self.origin_intent()
            L.need(intent is not None and 'centric_fork' in intent and self.current() is None,
                   "Unconfirmed historical fork required")
            out=self.w.preview(**rev(self.w))
            self.pending=(out["preview_id"],out["receipt_sha256"],rev(self.w))
            return {"status":"READY",**out,"origin_intent":intent}
    def restage_fork(self):
        with self._lock:
            self.pending=None
            return self.w.restage_centric_fork(**rev(self.w))
    @classmethod
    def open(cls,directory,*,expected_archive_sha256=None):
        record=s.Store(directory).read()
        L.need(record is not None,"No confirmed archive")
        check_record(record["current"])
        if expected_archive_sha256 is not None:
            L.need(record["archive_sha256"]==expected_archive_sha256,"Stale checkpoint pin")
        w=DurableWork.open(directory)
        L.need(w.status()["archive_sha256"]==record["archive_sha256"],"Archive changed during reopen")
        return cls(w)
    def status(self):return self.w.status()
    def current(self):return self.w.current()
    def preview(self,inp,*,correction=False):
        with self._lock:
            return self._preview(inp,correction=correction)
    def _preview(self,inp,*,correction=False):
        self.pending=None
        L.need(not self.status()["reconciliation_required"],"Reconcile before preview")
        intent=self.w.origin_intent();current=self.current()
        L.need(current is not None or intent is None or 'centric_fork' not in intent,'Review fixed historical proposal first')
        sess=c.mapping_session(inp,correction)
        if current is not None and sess["dataset"]==current["input"] and not correction:
            return {"status":"NOOP"}
        a=None if current is None else d.make_anchor(current["input"],current["state"])
        try:raw=d.build(sess,a)
        except ValueError as exc:return {"status":"HOLD","reason":str(exc)}
        self.w.stage(raw,expected_sha256=d.digest(raw),**rev(self.w))
        out=self.w.preview(**rev(self.w))
        self.pending=(out["preview_id"],out["receipt_sha256"],rev(self.w))
        return {"status":"READY",**out}
    def confirm(self,*,preview_id,receipt_sha256):
        with self._lock:
            return self._confirm(preview_id,receipt_sha256)
    def _confirm(self,preview_id,receipt_sha256):
        L.need(self.pending==(preview_id,receipt_sha256,rev(self.w)),"Stale/unreviewed Centric preview")
        approval=self.w.review(preview_id=preview_id,receipt_sha256=receipt_sha256,**rev(self.w))
        self.pending=None
        return self.w.confirm(**approval)
    def reconcile(self):
        with self._lock:
            self.pending=None
            return self.w.reconcile()
    def checkpoint(self,directory,path,*,expected_archive_sha256):
        with self._lock:
            return self._checkpoint(directory,path,expected_archive_sha256)
    def _checkpoint(self,directory,path,expected_archive_sha256):
        st=self.status()
        L.need(not st["reconciliation_required"] and st["archive_sha256"]==expected_archive_sha256
               and expected_archive_sha256 is not None,"Checkpoint not acknowledged")
        raw=r.capture(directory,expected_archive_sha256=expected_archive_sha256)["archive"]
        cur,_,_=s.parse_envelope(raw)
        L.need(cur==self.current(),"Checkpoint not current work")
        return r.export_file(raw,path,expected_sha256=expected_archive_sha256)

def inspect_history(selected,*,expected_work_id):
    """Read only explicitly selected, independently pinned original D3 archives.
    No directory scan, catalog database or claim of complete history.
    """
    L.need(type(expected_work_id) is str and len(expected_work_id)==32,"Explicit work identity required")
    revisions={}; common_origin=None; sources=[]
    for path,pin in selected:
        raw=r.read_backup(path,expected_sha256=pin)
        cur,prev,origin=s.parse_envelope(raw)
        L.need(origin is not None,"Origin-aware checkpoint required")
        if common_origin is None:common_origin=origin
        L.need(origin==common_origin,"Conflicting genesis provenance")
        sources.append({"archive_sha256":pin,"current_revision":cur["revision"],
                        "previous_revision":None if prev is None else prev["revision"]})
        for x in (prev,cur):
            if x is None:continue
            check_record(x)
            L.need(x["receipt"]["work_id"]==expected_work_id,"Different historical work")
            n=x["revision"]
            L.need(n not in revisions or revisions[n]==x,"Conflicting historical revision")
            revisions[n]=x
    keys=sorted(revisions)
    L.need(bool(keys),"Select at least one pinned checkpoint")
    for a,b in zip(keys,keys[1:]):
        if b==a+1:s.follows(revisions[a],revisions[b],common_origin)
    return {"revisions":{n:revisions[n] for n in keys},
            "gaps":[[a+1,b-1] for a,b in zip(keys,keys[1:]) if b>a+1],
            "before_first_not_retained":keys[0]>1,
            "coverage":"SELECTED_ONLY_NOT_EXHAUSTIVE",
            "origin_sha256":d.digest(d.canonical(common_origin)),
            "sources":sources}
def restore(path,destination,*,expected_sha256,expected_work_id,expected_revision,source_retired):
    raw=r.read_backup(path,expected_sha256=expected_sha256)
    cur,_,_=s.parse_envelope(raw);check_record(cur)
    L.need(cur["receipt"]["work_id"]==expected_work_id and cur["revision"]==expected_revision,
           "Stale or incompatible restore authority")
    return r.restore_copy(raw,destination,expected_sha256=expected_sha256,
                          expected_work_id=expected_work_id,expected_revision=expected_revision,
                          source_retired=source_retired)

def historical_reference(path,*,expected_sha256,expected_work_id,revision,expected_latest_revision):
    """Read an exact retained state for comparison or future fork review.
    No new D1 draft, genesis, migration, approval or write. The selected
    revision's artistic state and the source work's local revision are distinct.
    """
    raw=r.read_backup(path,expected_sha256=expected_sha256)
    cur,prev,origin=s.parse_envelope(raw)
    L.need(type(revision) is int and type(expected_latest_revision) is int and
           cur["revision"]==expected_latest_revision,"Explicit checkpoint revision required")
    L.need(origin is not None and cur["receipt"]["work_id"]==expected_work_id,"Source identity")
    selected=next((x for x in (cur,prev) if x is not None and x["revision"]==revision),None)
    check_record(selected)
    return {"record":selected,"source_archive_sha256":expected_sha256,
            "source_work_id":expected_work_id,"source_revision":revision,
            "source_commit_id":selected["commit_id"],
            "source_commit_receipt_sha256":selected["commit_receipt_sha256"],
            "source_session_sha256":d.digest(selected["session"]),
            "source_svg_sha256":d.digest(selected["svg"]),
            "source_state_sha256":selected["commit_receipt"]["state_sha256"],
            "source_origin_sha256":d.digest(d.canonical(origin)),
            "status":"REFERENCE_ONLY_NOT_FORK","publication_authorized":False}
