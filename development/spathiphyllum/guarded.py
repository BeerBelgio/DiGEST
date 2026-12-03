"""Experimental guarded commit boundary, not connected to any runtime route.
Trusted cooperating POSIX callers only. No production authorizer is supplied.
"""
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import stat

from . import preserved as P, revision, authority
from ._posix import UncertainCommit, replace_checked, sync_directory


@dataclass(frozen=True)
class Request:
    action: str
    target: str
    work_id: str
    expected: str | None
    payload_sha256: str
    result_sha256: tuple[str, ...]


def apply(root, work_id, action, expected, payload, *, authorize=None, fault=None, core=None, managed=False):
    """Apply one explicit action; no generic save/body write or legacy inheritance.

    In managed mode authorize(Request) must return an exact authority.Permit,
    whose ID is durably spent under this lock before any journal write. In
    unmanaged synthetic mode only, the callback must return exactly True.
    This seam is NOT an issuer or authentication mechanism.
    fault is an optional test hook (stage, write index); never a production route.
    Returns final digest. On uncertainty stop; recovery is a separate action.
    """
    if not callable(authorize):
        raise PermissionError('AUTHORITY_REQUIRED')
    P.uid(work_id)
    if expected is not None:
        P.hex_digest(expected)
    P.need(action in ('prepare', 'prepare_counter', 'review', 'confirm', 'discard', 'reconcile', 'restore', 'enroll', 'recover_ack'), 'ACTION')
    P.need(type(managed) is bool and (managed or action not in ('enroll', 'recover_ack')), 'MANAGED_REQUIRED')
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
        b = revision.decode(raw, core=core)
        P.need(b['work_id'] == work_id, 'WORK_ID')
        return b

    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        regular(fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        P.need(set(p.name for p in root.iterdir()) <= ({path.name, lock.name, authority.NAME}
               if managed else {path.name, lock.name}), 'WORK_INVENTORY')
        old = read()
        P.need((None if old is None else P.sha(old)) == expected, 'CAS')
        if action == 'enroll':
            P.exact(payload, '')
            if old is not None:
                existing = check(old)
                P.need(existing['schema'] == P.SCHEMA and existing['current'] is not None
                       and existing['pending'] is None and existing['intent'] is None,
                       'ENROLL_STATE')
            request = Request(action, str(path), work_id, expected, payload_hash,
                              () if expected is None else (expected,))
            authority.enroll(root, work_id, request, authorize)
            return expected
        ledger = authority.load(root, work_id) if managed else None
        if managed:
            authority.observe(ledger, expected)
            if action == 'recover_ack':
                P.exact(payload, 'ticket_sha256')
                P.hex_digest(payload['ticket_sha256'])
                if old is not None:
                    check(old)
                request = Request(action, str(path), work_id, expected, payload_hash,
                                  () if expected is None else (expected,))
                authority.recover(root, work_id, ledger, request, payload['ticket_sha256'], authorize)
                return expected
            P.need(ledger['pending'] is None, 'AUTHORITY_HOLD')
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
                P.need(b['schema'] == P.SCHEMA, 'COUNTER_CLOSED')
                P.exact(payload, 'snapshot preview_id')
                P.uid(payload['preview_id'])
                s = payload['snapshot']
                P.check_snapshot(s)
                P.need(q is None and (c is None or P.canon(c['snapshot']) == P.canon(s)), 'BUSY_OR_CONTINUITY')
                b['pending'] = dict(snapshot=s, receipt=P.receipt_for(work_id, c, s, 1 if c is None else c['revision'] + 1, payload['preview_id']), approval=None)
            elif action == 'prepare_counter':
                s = revision.prepare(b, payload, core)
                b['schema'] = revision.SCHEMA
                b['pending'] = dict(snapshot=s, receipt=P.receipt_for(work_id, c, s, 2, payload['preview_id']), approval=None)
            elif action == 'review':
                P.exact(payload, 'receipt approval_id')
                P.uid(payload['approval_id'])
                P.need(q and q['approval'] is None and P.canon(q['receipt']) == P.canon(payload['receipt']), 'REVIEW')
                q['approval'] = dict(approval_id=payload['approval_id'], receipt_sha256=P.digest(q['receipt']))
            elif action == 'discard':
                P.exact(payload, 'receipt')
                P.need(q and P.canon(q['receipt']) == P.canon(payload['receipt']), 'DISCARD')
                b['pending'] = None
                if b['schema'] == revision.SCHEMA:
                    b['schema'] = P.SCHEMA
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
                    items = (q if q is not None else c,) if b['schema'] == revision.SCHEMA else (q, c)
                    P.need(any(matches(x) and b['intent'] in (None, P.intent_for(x)) for x in items), 'RECONCILE')
                b['intent'] = None
            steps.append(P.seal(b))
        for raw in steps:
            check(raw)
        request = Request(action, str(path), work_id, expected, payload_hash, tuple(P.sha(raw) for raw in steps))
        if managed:
            ledger = authority.begin(root, work_id, ledger, request, authorize)
        elif authorize(request) is not True:
            raise PermissionError('AUTHORITY_DENIED')
        if action == 'reconcile' and steps == [old]:
            # Exact already-visible outcome: no rewrite, only explicit durability check.
            try:
                P.need(read() == old, 'CAS')
                sync_directory(root)
                if managed:
                    authority.finish(root, work_id, ledger, P.sha(old))
            except Exception as exc:
                raise UncertainCommit('STOP; durability uncertain') from exc
            return P.sha(old)
        previous = old
        # Sole supported replacement loop; policy and plan remain in this module.
        for index, raw in enumerate(steps):
            try:
                replace_checked(root, path, raw, previous=previous, read=read,
                                validate=check, fault=fault, index=index)
            except UncertainCommit:
                raise
            except Exception as exc:
                if managed or index > 0:
                    raise UncertainCommit('STOP; inspect and explicitly reconcile') from exc
                raise
            previous = raw
        if managed:
            try:
                authority.finish(root, work_id, ledger, P.sha(previous))
            except Exception as exc:
                raise UncertainCommit('STOP; authority acknowledgment uncertain') from exc
        return P.sha(previous)
    finally:
        os.close(fd)
