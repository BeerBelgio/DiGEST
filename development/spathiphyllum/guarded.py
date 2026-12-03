"""Experimental guarded commit boundary, not connected to any runtime route.
Trusted cooperating POSIX callers only. No production authorizer is supplied.
"""
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import stat
import tempfile

from . import preserved as P


class UncertainCommit(OSError):
    pass


@dataclass(frozen=True)
class Request:
    action: str
    target: str
    work_id: str
    expected: str | None
    payload_sha256: str
    result_sha256: tuple[str, ...]


def apply(root, work_id, action, expected, payload, *, authorize=None, fault=None):
    """Apply one explicit action; no generic save/body write or legacy inheritance.

    authorize(Request) must return exactly True, under lock, for this exact plan.
    It is a trusted integration seam, NOT an issuer or authentication mechanism.
    fault is an optional test hook (stage, write index); never a production route.
    Returns final digest. On uncertainty stop; recovery is a separate action.
    """
    if not callable(authorize):
        raise PermissionError('AUTHORITY_REQUIRED')
    P.uid(work_id)
    if expected is not None:
        P.hex_digest(expected)
    P.need(action in ('prepare', 'review', 'confirm', 'discard', 'reconcile', 'restore'), 'ACTION')
    root = Path(root)
    P.need(root.is_absolute() and root.resolve(strict=True) == root, 'WORK_PATH')
    info = root.stat()
    P.need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700, 'WORK_DIRECTORY')
    path, lock = root / 'dynamic-work.json', root / '.layout.lock'
    payload = bytes(payload) if type(payload) is bytes else P.strict(P.canon(payload))
    payload_hash = P.sha(payload) if type(payload) is bytes else P.digest(payload)

    def regular(fd):
        s = os.fstat(fd)
        P.need(stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_nlink == 1 and stat.S_IMODE(s.st_mode) == 0o600, 'FILE_TYPE')

    def read():
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, 'rb') as f:
            regular(f.fileno())
            raw = f.read(P.LIMIT + 1)
        P.need(len(raw) <= P.LIMIT, 'JOURNAL_SIZE')
        return raw

    def check(raw):
        b = P.decode(raw)
        P.need(b['work_id'] == work_id, 'WORK_ID')
        return b

    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        regular(fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        P.need(set(p.name for p in root.iterdir()) <= {path.name, lock.name}, 'WORK_INVENTORY')
        old = read()
        P.need((None if old is None else P.sha(old)) == expected, 'CAS')
        if action == 'restore':
            P.need(old is None and type(payload) is bytes, 'RESTORE_TARGET')
            b = check(payload)
            P.need(b['intent'] is None and b['current'] is not None and b['pending'] is None, 'RESTORE_STATE')
            steps = [payload]
        else:
            P.need(type(payload) is dict, 'PAYLOAD')
            b = dict(schema=P.SCHEMA, work_id=work_id, current=None, previous=None, pending=None, intent=None) if old is None else check(old)
            c, q = b['current'], b['pending']
            P.need(b['intent'] is None or action == 'reconcile', 'UNCERTAIN')
            steps = []
            if action == 'prepare':
                P.exact(payload, 'snapshot preview_id')
                P.uid(payload['preview_id'])
                s = payload['snapshot']
                P.check_snapshot(s)
                P.need(q is None and (c is None or P.canon(c['snapshot']) == P.canon(s)), 'BUSY_OR_CONTINUITY')
                b['pending'] = dict(snapshot=s, receipt=P.receipt_for(work_id, c, s, 1 if c is None else c['revision'] + 1, payload['preview_id']), approval=None)
            elif action == 'review':
                P.exact(payload, 'receipt approval_id')
                P.uid(payload['approval_id'])
                P.need(q and q['approval'] is None and P.canon(q['receipt']) == P.canon(payload['receipt']), 'REVIEW')
                q['approval'] = dict(approval_id=payload['approval_id'], receipt_sha256=P.digest(q['receipt']))
            elif action == 'discard':
                P.exact(payload, 'receipt')
                P.need(q and P.canon(q['receipt']) == P.canon(payload['receipt']), 'DISCARD')
                b['pending'] = None
            else:
                P.exact(payload, 'receipt approval')
                def matches(item):
                    return item and item['approval'] is not None and P.canon(item['receipt']) == P.canon(payload['receipt']) and P.canon(item['approval']) == P.canon(payload['approval'])
                if action == 'confirm':
                    P.need(matches(q), 'CONFIRM')
                    b['intent'] = P.intent_for(q)
                    steps.append(P.seal(b))
                    b.update(previous=c, current=dict(parent=P.record_hash(c), revision=q['receipt']['revision'], **q), pending=None)
                    steps.append(P.seal(b))
                else:
                    P.need(any(matches(x) and b['intent'] in (None, P.intent_for(x)) for x in (q, c)), 'RECONCILE')
                b['intent'] = None
            steps.append(P.seal(b))
        for raw in steps:
            check(raw)
        request = Request(action, str(path), work_id, expected, payload_hash, tuple(P.sha(raw) for raw in steps))
        if authorize(request) is not True:
            raise PermissionError('AUTHORITY_DENIED')
        def sync_directory():
            directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)

        if action == 'reconcile' and steps == [old]:
            # Exact already-visible outcome: no rewrite, only explicit durability check.
            P.need(read() == old, 'CAS')
            try:
                sync_directory()
            except OSError as exc:
                raise UncertainCommit('STOP; durability uncertain') from exc
            return P.sha(old)
        previous = old
        # Sole replacement loop: no supported path accepts an arbitrary body.
        for index, raw in enumerate(steps):
            name = None
            replaced = False
            try:
                stage, name = tempfile.mkstemp(prefix='.digest-stage-', dir=root)
                with os.fdopen(stage, 'wb') as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                if fault:
                    fault('before', index)
                staged = Path(name).read_bytes()
                P.need(staged == raw, 'STAGED_BYTES')
                check(staged)
                P.need(read() == previous, 'CAS')
                os.replace(name, path)
                replaced = True
                if fault:
                    fault('after', index)
                sync_directory()
                P.need(read() == raw, 'POSTCHECK')
            except Exception as exc:
                if replaced or index > 0:
                    raise UncertainCommit('STOP; inspect and explicitly reconcile') from exc
                raise
            finally:
                if name is not None:
                    Path(name).unlink(missing_ok=True)
            previous = raw
        return P.sha(previous)
    finally:
        os.close(fd)
