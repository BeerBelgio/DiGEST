"""Centric B over the existing DurableWork / D3 recovery contract.
All API use is explicit. No publication, autosave, automatic restore or fork.
"""
import copy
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
        self.w=w;self.pending=None
    @classmethod
    def create(cls,directory):return cls(DurableWork.create_genesis(directory))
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
        self.pending=None
        L.need(not self.status()["reconciliation_required"],"Reconcile before preview")
        sess=c.mapping_session(inp,correction);current=self.current()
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
        L.need(self.pending==(preview_id,receipt_sha256,rev(self.w)),"Stale/unreviewed Centric preview")
        approval=self.w.review(preview_id=preview_id,receipt_sha256=receipt_sha256,**rev(self.w))
        self.pending=None
        return self.w.confirm(**approval)
    def reconcile(self):
        self.pending=None
        return self.w.reconcile()
    def checkpoint(self,directory,path,*,expected_archive_sha256):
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
    revisions={}
    for path,pin in selected:
        raw=r.read_backup(path,expected_sha256=pin)
        cur,prev,_=s.parse_envelope(raw)
        for x in (prev,cur):
            if x is None:continue
            check_record(x)
            L.need(x["receipt"]["work_id"]==expected_work_id,"Different historical work")
            n=x["revision"]
            L.need(n not in revisions or revisions[n]==x,"Conflicting historical revision")
            revisions[n]=x
    keys=sorted(revisions)
    for a,b in zip(keys,keys[1:]):
        if b==a+1:s.follows(revisions[a],revisions[b])
    return {"revisions":{n:revisions[n] for n in keys},
            "gaps":[[a+1,b-1] for a,b in zip(keys,keys[1:]) if b>a+1],
            "before_first_not_retained":bool(keys and keys[0]>1),
            "coverage":"SELECTED_ONLY_NOT_EXHAUSTIVE"}
def restore(path,destination,*,expected_sha256,expected_work_id,expected_revision,source_retired):
    raw=r.read_backup(path,expected_sha256=expected_sha256)
    cur,_,_=s.parse_envelope(raw);check_record(cur)
    L.need(cur["receipt"]["work_id"]==expected_work_id and cur["revision"]==expected_revision,
           "Stale or incompatible restore authority")
    return r.restore_copy(raw,destination,expected_sha256=expected_sha256,
                          expected_work_id=expected_work_id,expected_revision=expected_revision,
                          source_retired=source_retired)
