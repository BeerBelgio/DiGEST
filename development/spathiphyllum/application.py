"""Fixed-work application adapter for the preserved v1/v2 development candidate.

Trusted local composition only; no HTTP routes or production authority issuer.
The supported API cannot select a different path, supply its own authorizer,
restore in place, or write raw journal bodies. Not an OS security sandbox.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import stat
from threading import RLock

from . import current, guarded, preserved as P, revision, authority

_MUTATIONS = frozenset(('prepare', 'prepare_counter', 'review', 'confirm', 'discard', 'reconcile', 'recover_ack'))


def _regular(fd):
    info = os.fstat(fd)
    P.need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
           and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600,
           'FILE_TYPE')


class Application:
    """One fixed directory identity, work ID and trusted authorization callback.

    Instantiate only in trusted composition, not from request parameters.
    Managed mode requires explicit enrollment and a durable exact-permit ledger.
    A pending ledger blocks delivery and mutations even after restart. An uncertain
    instance requires explicit acknowledgment; persistent journal intent still
    requires reconcile. Unmanaged mode remains for the old synthetic tests only.
    """

    def __init__(self, root, work_id, *, authorize, core=None, managed=False):
        P.uid(work_id)
        if not callable(authorize):
            raise PermissionError('AUTHORITY_REQUIRED')
        self._root = Path(root)
        P.need(self._root.is_absolute() and self._root.resolve(strict=True) == self._root,
               'WORK_PATH')
        info = self._root.stat()
        self._identity = (info.st_dev, info.st_ino)
        self._work = work_id
        self._authorize = authorize
        self._core = None if core is None else Path(core).resolve(strict=True)
        self._mutex = RLock()
        self._uncertain = False
        P.need(type(managed) is bool, 'MANAGED_REQUIRED')
        self._managed = managed
        self._check_root()

    def _check_root(self, *, inventory=True):
        root = self._root
        P.need(root.resolve(strict=True) == root, 'WORK_PATH')
        info = root.stat()
        P.need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
               and stat.S_IMODE(info.st_mode) == 0o700
               and (info.st_dev, info.st_ino) == self._identity, 'WORK_DIRECTORY')
        if inventory:
            P.need({p.name for p in root.iterdir()} <= ({'dynamic-work.json', '.layout.lock', authority.NAME}
                   if self._managed else {'dynamic-work.json', '.layout.lock'}),
                   'WORK_INVENTORY')

    @contextmanager
    def _capture(self, expected, *, allow_empty=False):
        if expected is not None or not allow_empty:
            P.hex_digest(expected)
        # Do not check inventory before acquiring the lock: a cooperating writer
        # may be staging a replacement. A read never creates a lock or journal.
        self._check_root(inventory=False)
        fd = os.open(self._root / '.layout.lock', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            _regular(fd)
            fcntl.flock(fd, fcntl.LOCK_SH)
            self._check_root()
            try:
                journal = os.open(self._root / 'dynamic-work.json',
                                  os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            except FileNotFoundError:
                if not allow_empty:
                    raise
                raw = None
            else:
                with os.fdopen(journal, 'rb') as stream:
                    _regular(stream.fileno())
                    raw = stream.read(P.LIMIT + 1)
            P.need((None if raw is None else P.sha(raw)) == expected, 'CAS')
            ledger = authority.load(self._root, self._work) if self._managed else None
            if ledger is not None:
                authority.observe(ledger, expected)
            body = None if raw is None else revision.decode(raw, core=self._core)
            P.need(body is None or body['work_id'] == self._work, 'WORK_ID')
            yield raw, body, ledger
        finally:
            os.close(fd)

    def dispatch(self, command):
        """Accept only the documented in-process commands and exact field sets.

        Mutation returns a digest; inspect returns metadata; current returns
        immutable captured bytes and bindings. No renderer or delivery route.
        """
        P.need(type(command) is dict, 'COMMAND')
        command = P.strict(P.canon(command))
        action = command.get('action')
        P.need(type(action) is str, 'ACTION')
        with self._mutex:
            if action in _MUTATIONS:
                P.exact(command, 'action expected payload')
                P.need(type(command['payload']) is dict, 'PAYLOAD')
                if self._uncertain and action not in ('reconcile', 'recover_ack'):
                    raise guarded.UncertainCommit('STOP; explicit reconciliation required')
                P.need(self._managed or action != 'recover_ack', 'MANAGED_REQUIRED')
                self._check_root(inventory=False)
                def grant(request):
                    self._check_root()
                    P.need(request.target == str(self._root / 'dynamic-work.json')
                           and request.work_id == self._work and request.action == action,
                           'AUTHORITY_BINDING')
                    return self._authorize(request)
                try:
                    result = guarded.apply(self._root, self._work, action, command['expected'],
                                           command['payload'], authorize=grant, core=self._core, managed=self._managed)
                except guarded.UncertainCommit:
                    self._uncertain = True
                    raise
                if action in ('reconcile', 'recover_ack'):
                    self._uncertain = False
                return result
            if action == 'authority_status':
                P.exact(command, 'action expected')
                P.need(self._managed, 'MANAGED_REQUIRED')
                with self._capture(command['expected'], allow_empty=True) as (_, body, ledger):
                    return dict(visible=command['expected'], acknowledged=ledger['acknowledged'],
                                pending=ledger['pending'] is not None,
                                ticket_sha256=P.digest(ledger), spent=len(ledger['spent']),
                                intent=body is not None and body['intent'] is not None)
            if action == 'propose_counter':
                P.exact(command, 'action expected preview_id')
                if self._uncertain:
                    raise guarded.UncertainCommit('STOP; explicit reconciliation required')
                with self._capture(command['expected']) as (raw, _, ledger):
                    P.need(ledger is None or ledger['pending'] is None, 'AUTHORITY_HOLD')
                    return revision.propose(raw, expected=command['expected'], work_id=self._work,
                                            preview_id=command['preview_id'], core=self._core)
            if action == 'inspect':
                P.exact(command, 'action expected')
                with self._capture(command['expected']) as (raw, body, ledger):
                    c, q, p = body['current'], body['pending'], body['previous']
                    s = c['snapshot'] if c else None
                    return dict(work_id=self._work, archive_sha256=P.sha(raw),
                                current=None if c is None else dict(
                                    revision=c['revision'], receipt=c['receipt'],
                                    receipt_sha256=P.digest(c['receipt']),
                                    artifact_sha256=s['artifact']['sha256'],
                                    state_sha256=P.digest(s['state']),
                                    represented_sha256=P.digest(s['represented'])),
                                pending=None if q is None else dict(receipt=q['receipt'], approval=q['approval']),
                                previous_revision=None if p is None else p['revision'],
                                reconciliation_required=self._uncertain or body['intent'] is not None or
                                (ledger is not None and ledger['pending'] is not None),
                                publication_authorized=False)
            if action == 'current':
                P.exact(command, 'action expected revision receipt_sha256 artifact_sha256 state_sha256 represented_sha256')
                if self._uncertain:
                    raise guarded.UncertainCommit('STOP; explicit reconciliation required')
                with self._capture(command['expected']) as (raw, _, ledger):
                    P.need(ledger is None or ledger['pending'] is None, 'AUTHORITY_HOLD')
                    return current.select(raw, work_id=self._work, core=self._core,
                                          **{k: v for k, v in command.items() if k != 'action'})
            raise ValueError('ACTION')
