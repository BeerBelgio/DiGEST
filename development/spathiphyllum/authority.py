"""Durable local admission metadata for a cooperating, fixed work.

Not a production issuer or a security boundary against arbitrary same-user code.
All functions that touch metadata require the caller's existing work lock.
The artistic journal format is unchanged. No automatic replay or recovery.
"""
from dataclasses import asdict, dataclass
import os
import stat

from . import preserved as P
from ._posix import replace_checked, sync_directory

NAME = '.foundation-authority.json'
SCHEMA = 'foundation-authority/1'
LIMIT = 2 * 1024 * 1024


@dataclass(frozen=True)
class Permit:
    """Unique issuer ID and exact reviewed Request; trusted callback only."""
    id: str
    request: object


def _hash(value):
    if value is not None:
        P.hex_digest(value)


def _read(root):
    try:
        fd = os.open(root / NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        P.need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
               and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600,
               'AUTHORITY_FILE')
        raw = stream.read(LIMIT + 1)
    P.need(len(raw) <= LIMIT, 'AUTHORITY_SIZE')
    return raw


def _decode(raw, root, work):
    P.need(type(raw) is bytes and 0 < len(raw) <= LIMIT, 'AUTHORITY_REQUIRED')
    envelope = P.strict(raw)
    P.exact(envelope, 'body sha256')
    s = envelope['body']
    P.need(P.seal(s) == raw, 'AUTHORITY_SEAL')
    P.exact(s, 'schema work_id target acknowledged spent pending')
    P.need(s['schema'] == SCHEMA and s['work_id'] == work
           and s['target'] == str(root / 'dynamic-work.json'), 'AUTHORITY_WORK')
    _hash(s['acknowledged'])
    spent = s['spent']
    P.need(type(spent) is dict, 'AUTHORITY_SPENT')
    for key, value in spent.items():
        P.uid(key); P.hex_digest(value)
    ticket = s['pending']
    if ticket is not None:
        P.exact(ticket, 'id request')
        P.uid(ticket['id'])
        req = ticket['request']
        P.exact(req, 'action target work_id expected payload_sha256 result_sha256')
        P.need(req['action'] in ('prepare', 'prepare_counter', 'review', 'confirm',
                                 'discard', 'reconcile', 'restore')
               and req['target'] == s['target'] and req['work_id'] == work
               and req['expected'] == s['acknowledged'], 'AUTHORITY_TICKET')
        P.hex_digest(req['payload_sha256'])
        P.need(type(req['result_sha256']) is list and 1 <= len(req['result_sha256']) <= 3,
               'AUTHORITY_PLAN')
        for digest in req['result_sha256']:
            P.hex_digest(digest)
        P.need(spent.get(ticket['id']) == P.digest(req), 'AUTHORITY_TICKET')
    return s


def load(root, work):
    return _decode(_read(root), root, work)


def observe(s, visible):
    """Only a known step may be diagnosed; divergence fails closed."""
    pending = s['pending']
    allowed = [s['acknowledged']]
    if pending is not None:
        allowed += pending['request']['result_sha256']
    P.need(visible in allowed, 'AUTHORITY_DIVERGENCE')


def _save(root, work, previous, body):
    replace_checked(root, root / NAME, P.seal(body), previous=previous,
                    read=lambda: _read(root), validate=lambda raw: _decode(raw, root, work),
                    prefix='.authority-stage-')


def _consume(s, req, authorize):
    grant = authorize(req)
    if type(grant) is not Permit or grant.request != req:
        raise PermissionError('EXACT_PERMIT_REQUIRED')
    P.uid(grant.id)
    if grant.id in s['spent']:
        raise PermissionError('PERMIT_SPENT')
    s['spent'][grant.id] = P.digest(asdict(req))
    return grant.id


def enroll(root, work, req, authorize):
    P.need(_read(root) is None, 'AUTHORITY_ALREADY_ENROLLED')
    s = dict(schema=SCHEMA, work_id=work, target=req.target,
             acknowledged=req.expected, spent={}, pending=None)
    _consume(s, req, authorize)
    sync_directory(root)
    _save(root, work, None, s)


def begin(root, work, s, req, authorize):
    P.need(s['pending'] is None, 'AUTHORITY_HOLD')
    observe(s, req.expected)
    previous = P.seal(s)
    grant_id = _consume(s, req, authorize)
    s['pending'] = dict(id=grant_id, request=asdict(req))
    _save(root, work, previous, s)
    return s


def finish(root, work, s, visible):
    P.need(s['pending'] is not None
           and visible == s['pending']['request']['result_sha256'][-1], 'AUTHORITY_OUTCOME')
    previous = P.seal(s)
    s.update(acknowledged=visible, pending=None)
    _save(root, work, previous, s)


def recover(root, work, s, req, ticket, authorize):
    """Explicitly acknowledge only a known visible outcome; never rewrite journal.

    Also permits a fresh exact durability acknowledgment of an already stable
    metadata record after an uncertain final metadata replace. A journal intent
    still requires a separate ordinary reconcile action.
    """
    P.need(ticket == P.digest(s), 'AUTHORITY_RECOVERY_BINDING')
    observe(s, req.expected)
    previous = P.seal(s)
    _consume(s, req, authorize)
    sync_directory(root)
    s.update(acknowledged=req.expected, pending=None)
    _save(root, work, previous, s)
