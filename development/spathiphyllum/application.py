"""Fixed-work application adapter for the preserved v1 development candidate.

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

from . import current, guarded, preserved as P, revision

_MUTATIONS = frozenset(('prepare', 'prepare_counter', 'review', 'confirm', 'discard', 'reconcile'))


def _regular(fd):
    info = os.fstat(fd)
    P.need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
           and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600,
           'FILE_TYPE')


class Application:
    """One fixed directory identity, work ID and trusted authorization callback.

    Instantiate only in trusted composition, not from request parameters.
    After an uncertain commit, the same instance requires explicit reconciliation.
    Restart loses this in-memory latch; external durable review/authority is still
    required before reopening a work whose acknowledgment was lost.
    """

    def __init__(self, root, work_id, *, authorize, core=None):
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
        self._check_root()

    def _check_root(self, *, inventory=True):
        root = self._root
        P.need(root.resolve(strict=True) == root, 'WORK_PATH')
        info = root.stat()
        P.need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
               and stat.S_IMODE(info.st_mode) == 0o700
               and (info.st_dev, info.st_ino) == self._identity, 'WORK_DIRECTORY')
        if inventory:
            P.need({p.name for p in root.iterdir()} <= {'dynamic-work.json', '.layout.lock'},
                   'WORK_INVENTORY')

    @contextmanager
    def _capture(self, expected):
        P.hex_digest(expected)
        # Do not check inventory before acquiring the lock: a cooperating writer
        # may be staging a replacement. A read never creates a lock or journal.
        self._check_root(inventory=False)
        fd = os.open(self._root / '.layout.lock', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            _regular(fd)
            fcntl.flock(fd, fcntl.LOCK_SH)
            self._check_root()
            journal = os.open(self._root / 'dynamic-work.json',
                              os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(journal, 'rb') as stream:
                _regular(stream.fileno())
                raw = stream.read(P.LIMIT + 1)
            P.need(P.sha(raw) == expected, 'CAS')
            body = revision.decode(raw, core=self._core)
            P.need(body['work_id'] == self._work, 'WORK_ID')
            yield raw, body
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
                if self._uncertain and action != 'reconcile':
                    raise guarded.UncertainCommit('STOP; explicit reconciliation required')
                self._check_root(inventory=False)
                def grant(request):
                    self._check_root()
                    P.need(request.target == str(self._root / 'dynamic-work.json')
                           and request.work_id == self._work and request.action == action,
                           'AUTHORITY_BINDING')
                    return self._authorize(request)
                try:
                    result = guarded.apply(self._root, self._work, action, command['expected'],
                                           command['payload'], authorize=grant, core=self._core)
                except guarded.UncertainCommit:
                    self._uncertain = True
                    raise
                if action == 'reconcile':
                    self._uncertain = False
                return result
            if action == 'propose_counter':
                P.exact(command, 'action expected preview_id')
                if self._uncertain:
                    raise guarded.UncertainCommit('STOP; explicit reconciliation required')
                with self._capture(command['expected']) as (raw, _):
                    return revision.propose(raw, expected=command['expected'], work_id=self._work,
                                            preview_id=command['preview_id'], core=self._core)
            if action == 'inspect':
                P.exact(command, 'action expected')
                with self._capture(command['expected']) as (raw, body):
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
                                reconciliation_required=self._uncertain or body['intent'] is not None,
                                publication_authorized=False)
            if action == 'current':
                P.exact(command, 'action expected revision receipt_sha256 artifact_sha256 state_sha256 represented_sha256')
                if self._uncertain:
                    raise guarded.UncertainCommit('STOP; explicit reconciliation required')
                with self._capture(command['expected']) as (raw, _):
                    return current.select(raw, work_id=self._work, core=self._core,
                                          **{k: v for k, v in command.items() if k != 'action'})
            raise ValueError('ACTION')
