"""Headless application contract / 0.1. No UI, service, automatic save or recovery.
Unbound D1 Signal Bars / Studio37 and Centric A/B. Existing bound E1/E2 APIs stay separate.
"""
from threading import RLock
import base64
import digest_session as d
import digest_store as s
import digest_recovery as r
from digest_durable import DurableWork
from durable_centric import CentricWork,inspect_history,rev
import centric_lab as L

SCHEMA="digest-evolution-application/0.1"
MODES={"session","centric-b"}
def need(ok,msg):
    if not ok:raise ValueError(msg)

class Engine:
    def __init__(self,worker):self.worker=worker
    def capabilities(self):
        return {"schema":SCHEMA,"modes":{
            "centric-a":["render_stateless"],
            "session":["create","open","preview","confirm","reconcile","checkpoint","restore"],
            "centric-b":["create","open","preview","confirm","reconcile","checkpoint","restore","history","historical_fork"]},
            "publication_authorized":False}
    def render_stateless(self,inp):
        x=self.worker({"op":"render","input":L.validate(inp),"mode":"A"})
        need(x["status"]=="READY" and x["mode"]=="A" and x["publication_authorized"] is False,"Stateless render refused")
        raw=base64.b64decode(x["svg"],validate=True)
        need(0<len(raw)<=6000000 and len(raw)==x["bytes"] and d.digest(raw)==x["svg_sha256"],"Stateless SVG integrity")
        return {"status":"READY","svg":raw,"svg_sha256":x["svg_sha256"],"publication_authorized":False}
    def create(self,directory,*,mode):
        need(mode in MODES,"Explicit work mode required")
        return Work(mode,CentricWork.create(directory) if mode=="centric-b" else DurableWork.create_genesis(directory),directory)
    def open(self,directory,*,mode,expected_sha256,expected_work_id):
        need(mode in MODES and type(expected_sha256) is str and type(expected_work_id) is str,"Explicit open authority required")
        record=s.Store(directory).read()
        need(record is not None and record["archive_sha256"]==expected_sha256,"Open pin mismatch")
        x=record["current"]
        need(x["receipt"]["work_id"]==expected_work_id,"Open work mismatch")
        renderer=x["receipt"]["d1_receipt"]["renderer"]
        need("e1_binding" not in x["receipt"] and (renderer=="centric-evolution-b" if mode=="centric-b" else renderer in ("signal-bars","studio37")),"Unsupported work mode")
        w=CentricWork.open(directory,expected_archive_sha256=expected_sha256) if mode=="centric-b" else DurableWork.open(directory)
        need(w.status()["archive_sha256"]==expected_sha256 and w.status()["work_id"]==expected_work_id,"Concurrent reopen")
        return Work(mode,w,directory)
    def historical_fork(self,directory,path,**authority):
        return Work("centric-b",CentricWork.create_fork(directory,path,**authority),directory)
    def history(self,selected,*,expected_work_id):
        return inspect_history(selected,expected_work_id=expected_work_id)
    def restore(self,path,directory,*,mode,expected_sha256,expected_work_id,expected_revision,source_retired):
        need(mode in MODES,"Explicit restore mode")
        raw=r.read_backup(path,expected_sha256=expected_sha256)
        cur,_,_=s.parse_envelope(raw)
        renderer=cur["receipt"]["d1_receipt"]["renderer"]
        need("e1_binding" not in cur["receipt"] and (renderer=="centric-evolution-b" if mode=="centric-b" else renderer in ("signal-bars","studio37")),"Unsupported restore mode")
        return r.restore_copy(raw,directory,expected_sha256=expected_sha256,expected_work_id=expected_work_id,
                              expected_revision=expected_revision,source_retired=source_retired)

class Work:
    def __init__(self,mode,work,directory):
        self.mode=mode;self._work=work;self.directory=directory;self._pending=None;self._lock=RLock()
    def status(self):return self._work.status()
    def current(self):return self._work.current()
    def origin(self):return self._work.origin()
    def origin_intent(self):return self._work.origin_intent()
    def preview(self,data,*,correction=False):
        with self._lock:
            self._pending=None
            if self.mode=="centric-b":return self._work.preview(data,correction=correction)
            need(correction is False,"D1 correction belongs to explicit session")
            doc=d.load(data,expected_sha256=d.digest(data))
            need(doc["engine"]["renderer"] in ("signal-bars","studio37"),"Explicit session renderer")
            w=self._work;w.stage(data,expected_sha256=d.digest(data),**rev(w))
            p=w.preview(**rev(w))
            self._pending=(p["preview_id"],p["receipt_sha256"],rev(w))
            return {"status":"READY",**p}
    def preview_fork(self):
        with self._lock:
            need(self.mode=="centric-b","Historical fork unavailable")
            return self._work.preview_fork()
    def restage_fork(self):
        with self._lock:
            need(self.mode=="centric-b","Historical fork unavailable")
            return self._work.restage_fork()
    def confirm(self,*,preview_id,receipt_sha256):
        with self._lock:
            w=self._work
            if self.mode=="centric-b":return w.confirm(preview_id=preview_id,receipt_sha256=receipt_sha256)
            need(self._pending==(preview_id,receipt_sha256,rev(w)),"Stale/unreviewed preview")
            approval=w.review(preview_id=preview_id,receipt_sha256=receipt_sha256,**rev(w))
            self._pending=None
            return w.confirm(**approval)
    def reconcile(self):
        with self._lock:
            self._pending=None
            return self._work.reconcile()
    def checkpoint(self,path,*,expected_sha256):
        with self._lock:
            w=self._work;st=w.status()
            need(not st["reconciliation_required"] and st["archive_sha256"]==expected_sha256 and expected_sha256 is not None,"Checkpoint not acknowledged")
            if self.mode=="centric-b":return w.checkpoint(self.directory,path,expected_archive_sha256=expected_sha256)
            raw=r.capture(self.directory,expected_archive_sha256=expected_sha256)["archive"]
            need(s.parse(raw)[0]==w.current(),"Checkpoint not current work")
            return r.export_file(raw,path,expected_sha256=expected_sha256)
