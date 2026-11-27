"""D3b isolated durable D2 coordinator. Trusted local POSIX files only.

Uses the explicit D2 prepared-confirmation interface; D3a remains unchanged.
No publication or automatic recovery.
"""
from threading import RLock
import digest_session as d
import digest_live as l
import digest_store as s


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

    @classmethod
    def create(cls, directory):
        store = s.Store(directory)
        if any(store.directory.iterdir()):
            raise l.Conflict('Create requires an explicitly empty work directory')
        if store.read() is not None:
            raise l.Conflict('Archive already exists')
        return cls(store, l.LiveWork(), None)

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
        return cls(store, work, ack['archive_sha256'])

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
            return self._work.stage(*args, **kwargs)

    def preview(self, **kwargs):
        with self._lock:
            self._ready()
            return self._work.preview(**kwargs)

    def review(self, **kwargs):
        with self._lock:
            self._ready()
            return self._work.review(**kwargs)

    def _adopt(self, proposal, archive_sha256):
        self._work.adopt_confirmation(proposal)
        self._archive_sha256 = archive_sha256
        self._pending = None

    def confirm(self, **kwargs):
        with self._lock:
            self._ready()
            old = self._work.current()
            proposal = self._work.prepare_confirmation(**kwargs)
            snapshot = proposal.snapshot()
            if snapshot == old:
                expected = self._archive_sha256
            else:
                expected = d.digest(s.archive(s.seal(snapshot), None if old is None else s.seal(old)))
            self._pending = (proposal, expected)
            # Pending set BEFORE any I/O. Any exception (including interruption)
            # retains it. No retry through confirm until reconcile explicitly.
            ack = self._store.save(snapshot, expected_archive_sha256=self._archive_sha256)
            if ack['archive_sha256'] != expected:
                raise ReconciliationRequired('Unexpected acknowledged archive')
            self._adopt(proposal, expected)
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
            proposal, expected = self._pending
            record = self._store.read()
            actual = None if record is None else record['archive_sha256']
            if actual == expected and record is not None and record['current'] == proposal.snapshot():
                ack = self._store.save(record['current'], expected_archive_sha256=actual)
                if ack != {'archive_sha256':actual,'changed':False}:
                    raise ReconciliationRequired('Archive changed during reconciliation')
                self._adopt(proposal, actual)
                return {'outcome':'CONFIRMED','archive_sha256':actual,'current':self.current()}
            if actual == self._archive_sha256 and (None if record is None else record['current']) == self._work.current():
                self._work.discard_confirmation(proposal)
                self._pending = None
                return {'outcome':'NOT_COMMITTED','archive_sha256':actual,'current':self.current()}
            raise ReconciliationRequired('Archive differs from both known outcomes; inspect or reopen explicitly')
