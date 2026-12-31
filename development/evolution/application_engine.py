"""Headless application contract. Explicit renderer/profile routes over existing core.
No UI, source acquisition, migration, automatic save, retention or publication.
"""
from threading import RLock
import base64
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_e1_binding as e1
import digest_stateful_binding as e2a
import digest_mapping_binding as e2b
from digest_durable import DurableWork
from durable_centric import CentricWork,inspect_history,rev
import centric_lab as L

SCHEMA="digest-evolution-application/0.2"
BOUND={"e1","e2a","e2b"}
MODES={"session","centric-b"}|BOUND
COMMON=["create","open","confirm","reconcile","checkpoint","restore","status","current","origin","origin_intent"]
PROFILES=[
    {"mode":"centric-a","renderer":"centric","profile":"derived-test-stateless","operations":["render_stateless","reference_input"]},
    {"mode":"centric-b","renderer":"centric-evolution-b","profile":"derived-test-root/fork","operations":COMMON+["preview","history","historical_fork","preview_fork","restage_fork"]},
    {"mode":"session","renderer":"signal-bars","profile":"unbound-D1","operations":COMMON+["preview"]},
    {"mode":"session","renderer":"studio37","profile":"unbound-D1","operations":COMMON+["preview"]},
    {"mode":"e1","renderer":"signal-bars","profile":"manual-synthetic / sealed-B4-Chronicle","operations":COMMON+["preview_bound","historical_fork","preview_fork"]},
    {"mode":"e2a","renderer":"studio37","profile":"manual-level-stateful","operations":COMMON+["preview_bound","historical_fork","preview_fork","restage_fork"]},
    {"mode":"e2b","renderer":"signal-bars","profile":"fixed-manual-mapping / E2c-fork","operations":COMMON+["preview_bound","historical_fork","preview_fork","restage_fork","compile_mapping"]},
    {"mode":"e2b","renderer":"studio37","profile":"fixed-manual-mapping / E2c-fork","operations":COMMON+["preview_bound","historical_fork","preview_fork","restage_fork","compile_mapping"]},
]
def need(ok,msg):
    if not ok:raise ValueError(msg)

def record_mode(x):
    renderer=x["receipt"]["d1_receipt"]["renderer"]
    binding=x["receipt"].get("e1_binding")
    if binding is None:
        if renderer=="centric-evolution-b":return "centric-b"
        if renderer in ("signal-bars","studio37"):return "session"
    else:
        schema=binding["schema"]
        if renderer=="signal-bars" and schema==e1.SCHEMA:return "e1"
        if renderer=="studio37" and schema in (e2a.SCHEMA,e2a.FORK_SCHEMA):return "e2a"
        if renderer in ("signal-bars","studio37") and schema in e2b.SCHEMAS:return "e2b"
    raise ValueError("Unsupported work profile")

class Engine:
    def __init__(self,worker):self.worker=worker
    def capabilities(self):
        import copy
        profiles=copy.deepcopy(PROFILES)
        return {"schema":SCHEMA,"profiles":profiles,
                "modes":{p["mode"]:p["operations"] for p in profiles},
                "legacy_advisory_retention":"EXISTING_DIRECT_API_ONLY",
                "publication_authorized":False}
    def reference_input(self):return L.validate(self.worker({"op":"reference"}))
    def render_stateless(self,inp):
        x=self.worker({"op":"render","input":L.validate(inp),"mode":"A"})
        need(x["status"]=="READY" and x["mode"]=="A" and x["publication_authorized"] is False,"Stateless render refused")
        raw=base64.b64decode(x["svg"],validate=True)
        need(0<len(raw)<=6000000 and len(raw)==x["bytes"] and d.digest(raw)==x["svg_sha256"],"Stateless SVG integrity")
        return {"status":"READY","svg":raw,"svg_sha256":x["svg_sha256"],"publication_authorized":False}
    def compile_mapping(self,dataset,preset,*,anchor=None):
        from e2b_mapping import compile_plan
        return compile_plan(dataset,preset,anchor=anchor)
    def create(self,directory,*,mode,**profile):
        need(mode in MODES,"Explicit work mode required")
        if mode=="e2b":
            need(set(profile)=={"preset","source_instance"},"Explicit fixed mapping pin required")
            w=DurableWork.create_e2b(directory,**profile)
        else:
            need(not profile,"Unexpected profile parameters")
            w=(CentricWork.create(directory) if mode=="centric-b" else
               DurableWork.create_e1(directory) if mode in ("e1","e2a") else
               DurableWork.create_genesis(directory))
        return Work(mode,w,directory)
    def open(self,directory,*,mode,expected_sha256,expected_work_id):
        need(mode in MODES and type(expected_sha256) is str and type(expected_work_id) is str,"Explicit open authority required")
        record=s.Store(directory).read()
        need(record is not None and record["archive_sha256"]==expected_sha256,"Open pin mismatch")
        x=record["current"]
        need(x["receipt"]["work_id"]==expected_work_id,"Open work mismatch")
        need(record_mode(x)==mode,"Unsupported work mode")
        w=CentricWork.open(directory,expected_archive_sha256=expected_sha256) if mode=="centric-b" else DurableWork.open(directory)
        need(w.status()["archive_sha256"]==expected_sha256 and w.status()["work_id"]==expected_work_id,"Concurrent reopen")
        return Work(mode,w,directory)
    def historical_fork(self,directory,path,*,mode="centric-b",expected_sha256,expected_work_id,revision,expected_latest_revision):
        need(mode in BOUND|{"centric-b"},"Historical fork not exposed for this mode")
        auth=dict(expected_sha256=expected_sha256,expected_work_id=expected_work_id,revision=revision,expected_latest_revision=expected_latest_revision)
        if mode=="centric-b":return Work(mode,CentricWork.create_fork(directory,path,**auth),directory)
        raw=r.read_backup(path,expected_sha256=expected_sha256)
        cur,_,origin=s.parse_envelope(raw)
        need(cur["receipt"]["work_id"]==expected_work_id and record_mode(cur)==mode,"Fork source identity/profile")
        need(origin is not None and origin["intent"]["source"] is None,"Nested fork HOLD")
        create={"e1":DurableWork.create_e1_fork,"e2a":DurableWork.create_e2a_fork,"e2b":DurableWork.create_e2c_fork}[mode]
        del auth["expected_work_id"]
        return Work(mode,create(directory,raw,**auth),directory)
    def history(self,selected,*,expected_work_id):
        return inspect_history(selected,expected_work_id=expected_work_id)
    def restore(self,path,directory,*,mode,expected_sha256,expected_work_id,expected_revision,source_retired):
        need(mode in MODES,"Explicit restore mode")
        raw=r.read_backup(path,expected_sha256=expected_sha256)
        cur,_,_=s.parse_envelope(raw)
        need(record_mode(cur)==mode,"Unsupported restore mode")
        return r.restore_copy(raw,directory,expected_sha256=expected_sha256,expected_work_id=expected_work_id,
                              expected_revision=expected_revision,source_retired=source_retired)

class Work:
    def __init__(self,mode,work,directory):
        self.mode=mode;self._work=work;self.directory=directory;self._pending=None;self._lock=RLock()
    def status(self):return self._work.status()
    def current(self):return self._work.current()
    def origin(self):return self._work.origin()
    def origin_intent(self):return self._work.origin_intent()
    def _render_pending(self):
        w=self._work;p=w.preview(**rev(w))
        self._pending=(p["preview_id"],p["receipt_sha256"],rev(w))
        return {"status":"READY",**p}
    def _centric_pending(self,out):
        if out["status"]=="READY":
            self._pending=(out["preview_id"],out["receipt_sha256"],rev(self._work))
        return out
    def preview(self,data,*,correction=False):
        with self._lock:
            self._pending=None
            if self.mode=="centric-b":return self._centric_pending(self._work.preview(data,correction=correction))
            need(self.mode=="session","Use explicit bound-source preview")
            need(correction is False,"D1 correction belongs to explicit session")
            doc=d.load(data,expected_sha256=d.digest(data))
            need(doc["engine"]["renderer"] in ("signal-bars","studio37"),"Explicit session renderer")
            w=self._work;w.stage(data,expected_sha256=d.digest(data),**rev(w))
            return self._render_pending()
    def preview_bound(self,**source):
        with self._lock:
            self._pending=None
            need(self.mode in BOUND,"Bound-source profile required")
            w=self._work;intent=w.origin_intent()
            need(w.current() is not None or intent is None or intent["source"] is None,"Review fixed historical proposal first")
            stage={"e1":w.stage_e1,"e2a":w.stage_e2a,"e2b":w.stage_e2b}[self.mode]
            stage(**rev(w),**source)
            return self._render_pending()
    def preview_fork(self):
        with self._lock:
            self._pending=None
            if self.mode=="centric-b":return self._centric_pending(self._work.preview_fork())
            need(self.mode in BOUND,"Historical fork unavailable")
            intent=self.origin_intent()
            need(intent is not None and intent["source"] is not None and self.current() is None,"Unconfirmed historical fork required")
            return {**self._render_pending(),"origin_intent":intent}
    def restage_fork(self):
        with self._lock:
            self._pending=None
            if self.mode=="centric-b":return self._work.restage_fork()
            need(self.mode in ("e2a","e2b"),"Historical restage unavailable")
            w=self._work
            return (w.restage_e2a_fork if self.mode=="e2a" else w.restage_e2c_fork)(**rev(w))
    def confirm(self,*,preview_id,receipt_sha256):
        with self._lock:
            w=self._work
            need(self._pending==(preview_id,receipt_sha256,rev(w)),"Stale/unreviewed preview")
            if self.mode=="centric-b":
                self._pending=None
                return w.confirm(preview_id=preview_id,receipt_sha256=receipt_sha256)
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
