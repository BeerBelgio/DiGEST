"""D3b isolated durable D2 coordinator. Trusted local POSIX files only.

Uses the explicit D2 prepared-confirmation interface and versioned origin envelope.
No publication or automatic recovery.
"""
from threading import RLock
import digest_session as d
import digest_live as l
import digest_store as s
import digest_origin as g


class ReconciliationRequired(l.Conflict):
    """No mutation permitted until explicit reconciliation or verified reopen."""


def _hydrate(snapshot):
    """Rebuild exact D2 committed state, not a new preview or a new approval."""
    # Store.read has validated the sealed record; validate again at this boundary.
    snap = s.unseal(s.seal(snapshot))
    return l.LiveWork.from_validated_snapshot(snap)


class DurableWork:
    """Explicit create/open; all mutating operations serialized by coordinator.

    current() is last locally acknowledged snapshot, not a live cross-process
    read. CAS protects commit; no background refresh. On any store exception,
    hold the proposal privately and block writes until explicit reconciliation.
    """
    def __init__(self, store, work, archive_sha256):
        self._store, self._work = store, work
        self._archive_sha256 = archive_sha256
        self._lock = RLock()
        self._pending = None
        self._origin_intent = None
        self._origin = None

    @classmethod
    def create(cls, directory):
        store = s.Store(directory)
        if any(store.directory.iterdir()):
            raise l.Conflict('Create requires an explicitly empty work directory')
        if store.read() is not None:
            raise l.Conflict('Archive already exists')
        return cls(store, l.LiveWork(), None)

    @classmethod
    def create_genesis(cls, directory):
        """Explicit origin-aware root; legacy create remains unchanged during staging."""
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'])
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        return w

    @classmethod
    def create_e1(cls, directory):
        """Experimental opt-in only; never migrates an existing work."""
        w=cls.create_genesis(directory)
        w._work._e1_enabled=True
        return w

    @classmethod
    def create_e2b(cls,directory,*,preset,source_instance):
        import digest_mapping_binding as m
        pin=m.pin(preset,source_instance)
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'],e2b_pin=pin)
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        w._work._e1_enabled=True;w._work._e2b_pin=pin
        return w

    def stage_e2b(self,**source):
        with self._lock:
            self._ready()
            return self._work.stage_e2b(**source)

    def stage_e1(self, **source):
        with self._lock:
            self._ready()
            return self._work.stage_e1(**source)

    def stage_e2a(self, **source):
        with self._lock:
            self._ready()
            return self._work.stage_e2a(**source)

    @classmethod
    def create_fork(cls, directory, raw, *, expected_sha256, revision):
        """Validate exact source bytes, then stage the selected immutable fork draft."""
        import digest_recovery as r
        plan=r.genesis_fork_plan(raw,expected_sha256=expected_sha256,revision=revision)
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'],plan['source'])
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        w.stage(plan['draft'],expected_sha256=d.digest(plan['draft']),live_revision=0,draft_revision=0)
        return w

    @classmethod
    def create_e1_fork(cls, directory, raw, *, expected_sha256, revision, expected_latest_revision):
        """Explicit fork of retained E1 revision; floor from same pinned archive only."""
        import digest_recovery as r
        import chronicle_adapter as c
        plan=r.e1_fork_plan(raw,expected_sha256=expected_sha256,revision=revision,expected_latest_revision=expected_latest_revision)
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'],plan['source'],e1_fork=plan['continuity'])
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        w._work._e1_enabled=True;w._work._e1_floor=plan['continuity']['floor']
        w._work._stage(w._work._work,plan['draft'],d.digest(plan['draft']),0,c.canonical(plan['historical']))
        return w

    @classmethod
    def create_e2a_fork(cls, directory, raw, *, expected_sha256, revision, expected_latest_revision):
        import digest_recovery as r
        plan=r.e2a_fork_plan(raw,expected_sha256=expected_sha256,revision=revision,expected_latest_revision=expected_latest_revision)
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'],plan['source'],e2a_fork=plan['continuity'])
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        w._work._e1_enabled=True;w._work._e2a_fork_source=plan['historical']
        w._work._stage(w._work._work,plan['draft'],d.digest(plan['draft']),0,b'historical-fork')
        return w

    @classmethod
    def create_e2c_fork(cls, directory, raw, *, expected_sha256, revision, expected_latest_revision):
        import digest_recovery as r
        plan=r.e2c_fork_plan(raw,expected_sha256=expected_sha256,revision=revision,expected_latest_revision=expected_latest_revision)
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'],plan['source'],e2b_pin=plan['pin'],e2c_fork=plan['continuity'])
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        w._work._e1_enabled=True;w._work._e2b_pin=plan['pin'];w._work._e2a_fork_source=plan['historical']
        w._work._stage(w._work._work,plan['draft'],d.digest(plan['draft']),0,b'historical-fork')
        return w

    @classmethod
    def create_centric_fork(cls, directory, raw, *, expected_sha256, expected_work_id, revision, expected_latest_revision):
        import digest_recovery as r
        plan=r.centric_fork_plan(raw,expected_sha256=expected_sha256,expected_work_id=expected_work_id,
                                 revision=revision,expected_latest_revision=expected_latest_revision)
        w=cls.create(directory)
        w._origin_intent=g.intent(w._work.status()['work_id'],plan['source'],centric_fork=plan['continuity'])
        w._work._origin_intent_sha256=g.sha(w._origin_intent)
        w._work._e2a_fork_source=plan['historical']
        w.stage(plan['draft'],expected_sha256=d.digest(plan['draft']),live_revision=0,draft_revision=0)
        return w

    def restage_centric_fork(self, *, live_revision, draft_revision):
        return self._restage_historical_fork('centric_fork',live_revision=live_revision,draft_revision=draft_revision)

    def restage_e2c_fork(self, *, live_revision, draft_revision):
        return self._restage_historical_fork('e2c_fork',live_revision=live_revision,draft_revision=draft_revision)

    def restage_e2a_fork(self, *, live_revision, draft_revision):
        return self._restage_historical_fork('e2a_fork',live_revision=live_revision,draft_revision=draft_revision)

    def _restage_historical_fork(self, mode, *, live_revision, draft_revision):
        """Explicit retry of the fixed historical proposal after failed first save."""
        with self._lock, self._work._lock:
            self._ready()
            w=self._work._base(live_revision,draft_revision)
            historical=self._work._e2a_fork_source
            if self._origin_intent is None or mode not in self._origin_intent or historical is None or w.live is not None or self._origin is not None or w.draft is not None:
                raise l.Conflict('Only a discarded unconfirmed historical fork can be restaged')
            draft=historical['session']
            return self._work._stage(w,draft,d.digest(draft),0,b'historical-fork')

    def origin_intent(self):
        """Detached proposal for explicit review before any commit."""
        with self._lock:
            return None if self._origin_intent is None else d.contract.strict_load(d.canonical(self._origin_intent))

    def origin(self):
        """Detached immutable origin; None until first confirmed durable commit."""
        with self._lock:
            return None if self._origin is None else d.contract.strict_load(d.canonical(self._origin))

    @classmethod
    def open(cls, directory):
        store = s.Store(directory)
        record = store.read()
        if record is None:
            raise l.Conflict('No confirmed archive; do not silently bootstrap')
        # Read/validate, then exact latest retry to sync directory without rewrite.
        work = _hydrate(record['current'])
        ack = store.save(record['current'], expected_archive_sha256=record['archive_sha256'])
        if ack != {'archive_sha256':record['archive_sha256'],'changed':False}:
            raise ReconciliationRequired('Archive changed during open')
        w=cls(store, work, ack['archive_sha256'])
        w._origin=record.get('origin')
        if w._origin is not None:
            w._origin_intent=w._origin['intent']
            if 'e1_fork' in w._origin_intent:w._work._e1_floor=w._origin_intent['e1_fork']['floor']
            if 'e2b_pin' in w._origin_intent:w._work._e2b_pin=w._origin_intent['e2b_pin']
        return w

    def _ready(self):
        if self._pending is not None:
            raise ReconciliationRequired('Resolve prior save outcome before mutation')

    def status(self):
        with self._lock:
            return {**self._work.status(), 'archive_sha256':self._archive_sha256,
                    'reconciliation_required':self._pending is not None,
                    'snapshot_scope':'LAST_LOCAL_ACKNOWLEDGED'}

    def current(self):
        with self._lock:
            return self._work.current()

    def stage(self, *args, **kwargs):
        with self._lock:
            self._ready()
            if self._origin_intent is not None and self._origin is None and self._origin_intent['source'] is not None:
                data=args[0] if args else kwargs.get('data')
                if type(data) is not bytes or d.digest(data)!=self._origin_intent['source']['draft_sha256']:
                    raise l.Conflict('First fork draft must match verified source plan')
            return self._work.stage(*args, **kwargs)

    def preview(self, **kwargs):
        with self._lock:
            self._ready()
            return self._work.preview(**kwargs)

    def review(self, **kwargs):
        with self._lock:
            self._ready()
            return self._work.review(**kwargs)

    def _adopt(self, proposal, archive_sha256, origin):
        self._work.adopt_confirmation(proposal)
        self._work._e2a_fork_source=None
        self._archive_sha256 = archive_sha256
        self._origin = origin
        self._pending = None

    def confirm(self, **kwargs):
        with self._lock:
            self._ready()
            old = self._work.current()
            proposal = self._work.prepare_confirmation(**kwargs)
            snapshot = proposal.snapshot()
            origin=self._origin
            if old is None and self._origin_intent is not None:
                origin=g.finalize(self._origin_intent,snapshot)
            if snapshot == old:
                expected = self._archive_sha256
            else:
                expected = d.digest(s.archive(s.seal(snapshot), None if old is None else s.seal(old), origin=origin))
            self._pending = (proposal, expected, origin)
            # Pending set BEFORE any I/O. Any exception (including interruption)
            # retains it. No retry through confirm until reconcile explicitly.
            extra={} if self._origin_intent is None else {'origin_intent':self._origin_intent}
            ack = self._store.save(snapshot, expected_archive_sha256=self._archive_sha256, **extra)
            if ack['archive_sha256'] != expected:
                raise ReconciliationRequired('Unexpected acknowledged archive')
            self._adopt(proposal, expected, origin)
            return snapshot

    def reconcile(self):
        """Resolve only the exact old or proposed archive, never promote a third.

        Proposed: re-sync exact latest record, adopt it. Old: discard pending
        draft/approval, no automatic reapply. Missing non-genesis or corrupt or
        competing history stays blocked; user must explicitly inspect/reopen.
        """
        with self._lock:
            if self._pending is None:
                raise l.Conflict('No pending save outcome')
            proposal, expected, origin = self._pending
            record = self._store.read()
            actual = None if record is None else record['archive_sha256']
            if actual == expected and record is not None and record['current'] == proposal.snapshot():
                ack = self._store.save(record['current'], expected_archive_sha256=actual)
                if ack != {'archive_sha256':actual,'changed':False}:
                    raise ReconciliationRequired('Archive changed during reconciliation')
                self._adopt(proposal, actual, origin)
                return {'outcome':'CONFIRMED','archive_sha256':actual,'current':self.current()}
            if actual == self._archive_sha256 and (None if record is None else record['current']) == self._work.current():
                self._work.discard_confirmation(proposal)
                self._pending = None
                return {'outcome':'NOT_COMMITTED','archive_sha256':actual,'current':self.current()}
            raise ReconciliationRequired('Archive differs from both known outcomes; inspect or reopen explicitly')
