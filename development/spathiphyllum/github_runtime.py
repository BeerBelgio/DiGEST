"""FC07 hosted demo. Fixed fictional work; no external input or production issuer."""
import argparse
import base64
import os
from pathlib import Path
import re

from . import application, authority, current, guarded, preserved as P
from .test_foundation import sample  # Same invented FC06 qualification input.

WORK = '7' * 32
JOURNAL = 'dynamic-work.json'
FILES = (JOURNAL, authority.NAME)
LIMIT = 256 * 1024
SCHEMA = 'digest-fc07-synthetic-checkpoint/1'


def permit_id(revision, action):
    return P.sha(f'FC07:{revision}:{action}'.encode())[:32]


def issuer(root, revision, action, expected, payload):
    """Simulation of a single exact command, scoped to this fixed fictional work."""
    P.need((revision == 0 and action == 'enroll') or
           (revision in (1, 2) and action in ('prepare', 'review', 'confirm')), 'ISSUER_ACTION')
    if action == 'prepare':
        P.need(payload['snapshot'] == sample(), 'ISSUER_FIXTURE')

    def authorize(req):
        P.need((req.work_id, req.target, req.action, req.expected, req.payload_sha256) ==
               (WORK, str(root / JOURNAL), action, expected, P.digest(payload)), 'ISSUER_SCOPE')
        return authority.Permit(permit_id(revision, action), req)
    return authorize


def view(root):
    return application.Application(root, WORK, managed=True, authorize=lambda _: False)


def expect_current(root, revision):
    raw = (root / JOURNAL).read_bytes()
    h = P.sha(raw)
    app = view(root)
    status = app.dispatch(dict(action='authority_status', expected=h))
    P.need(status['acknowledged'] == h and not status['pending'] and not status['intent'],
           'UNACKNOWLEDGED')
    body = P.decode(raw)
    record = body['current']
    P.need(record and record['revision'] == revision and body['pending'] is None and
           record['snapshot'] == sample(), 'FIXTURE_CURRENT')
    ledger = authority.load(root, WORK)
    ids = {permit_id(0, 'enroll')} | {permit_id(i, act) for i in range(1, revision + 1)
                                      for act in ('prepare', 'review', 'confirm')}
    P.need(set(ledger['spent']) == ids, 'AUTHORITY_HISTORY')
    info = app.dispatch(dict(action='inspect', expected=h))['current']
    selection = app.dispatch(dict(action='current', expected=h,
                                  **{k: v for k, v in info.items() if k != 'receipt'}))
    P.need(not selection.publication_authorized, 'PUBLICATION')
    return h, record


def command(root, revision, name, expected, **payload):
    auth = issuer(root, revision, name, expected, payload)
    app = application.Application(root, WORK, managed=True, authorize=auth)
    return app.dispatch(dict(action=name, expected=expected, payload=payload))


def advance(root, *, revision, parent):
    """An acknowledged duplicate delivery returns the existing result."""
    if (root / JOURNAL).exists():
        body = P.decode((root / JOURNAL).read_bytes())
        if body['current'] and body['current']['revision'] == revision:
            h, record = expect_current(root, revision)
            P.need(record['parent'] == parent, 'EVENT_CONFLICT')
            return h
        h, record = expect_current(root, revision - 1)
        P.need(P.record_hash(record) == parent, 'PARENT')
    else:
        P.need(revision == 1 and parent is None, 'GENESIS')
        guarded.apply(root, WORK, 'enroll', None, {}, managed=True,
                      authorize=issuer(root, 0, 'enroll', None, {}))
        h = None
    h = command(root, revision, 'prepare', h, snapshot=sample(), preview_id=f'{revision:032x}')
    q = view(root).dispatch(dict(action='inspect', expected=h))['pending']
    h = command(root, revision, 'review', h, receipt=q['receipt'], approval_id=f'{revision+10:032x}')
    q = view(root).dispatch(dict(action='inspect', expected=h))['pending']
    return command(root, revision, 'confirm', h, **q)


def checkpoint(root, revision):
    expect_current(root, revision)
    return P.canon(dict(schema=SCHEMA, work=WORK, revision=revision,
                        files={n: base64.b64encode((root / n).read_bytes()).decode() for n in FILES}))


def unpack(raw, pin, revision):
    P.hex_digest(pin)
    P.need(len(raw) <= LIMIT and P.sha(raw) == pin, 'CHECKPOINT_DIGEST')
    doc = P.strict(raw)
    P.exact(doc, 'schema work revision files')
    P.need(doc['schema'] == SCHEMA and doc['work'] == WORK and type(doc['revision']) is int
           and doc['revision'] == revision, 'CHECKPOINT_SCOPE')
    P.exact(doc['files'], ' '.join(FILES))
    return {n: base64.b64decode(doc['files'][n], validate=True) for n in FILES}


def restore(root, raw, pin, revision):
    files = unpack(raw, pin, revision)
    # A fresh VM re-creates the same physical absolute path. Never rebind metadata.
    root.mkdir(mode=0o700, exist_ok=False)
    for n, data in files.items():
        fd = os.open(root / n, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
    (root / '.layout.lock').touch(mode=0o600, exist_ok=False)
    return expect_current(root, revision)


def verify(root, raw, pin, seed, seed_pin):
    _, record = restore(root, raw, pin, 2)
    old = unpack(seed, seed_pin, 1)
    prior = P.decode(old[JOURNAL])['current']
    body = P.decode((root / JOURNAL).read_bytes())
    P.need(body['previous'] == prior and P.record_hash(prior) == record['parent'], 'LAST_GOOD')
    # Seed is pinned by its producer. Check the original request bindings as
    # well as the spent IDs when crossing the second VM boundary.
    seed_spent = P.strict(old[authority.NAME])['body']['spent']
    spent = authority.load(root, WORK)['spent']
    P.need(len(seed_spent) == 4 and seed_spent.items() <= spent.items(), 'PERMIT_CONTINUITY')
    info = prior['snapshot']
    # Rollback rehearsal is a read-only selection of the pinned last-good revision.
    selected = current.select(old[JOURNAL], expected=P.sha(old[JOURNAL]), work_id=WORK,
                              revision=1, receipt_sha256=P.digest(prior['receipt']),
                              artifact_sha256=info['artifact']['sha256'], state_sha256=P.digest(info['state']),
                              represented_sha256=P.digest(info['represented']))
    P.need(not selected.publication_authorized and info == record['snapshot'] and
           checkpoint(root, 2) == raw, 'ROLLBACK_OR_GROWTH')
    print('verified revisions 1 and 2; 7 spent permits; unchanged memory; credit delta 0')


def read_input(name):
    with (Path('handoff') / name / 'checkpoint.json').open('rb') as f:
        return f.read(LIMIT + 1)


def run(phase):
    os.umask(0o077)
    run_id = os.environ['GITHUB_RUN_ID']
    P.need(re.fullmatch(r'[1-9][0-9]{0,20}', run_id), 'RUN_ID')
    root = Path('/tmp').resolve() / ('digest-fc07-synthetic-' + run_id)
    if phase == 'seed':
        root.mkdir(mode=0o700, exist_ok=False)
        advance(root, revision=1, parent=None)
        revision = 1
    elif phase == 'advance':
        _, old = restore(root, read_input('seed'), os.environ['SEED_PIN'], 1)
        parent = P.record_hash(old)
        advance(root, revision=2, parent=parent)
        before = checkpoint(root, 2)
        advance(root, revision=2, parent=parent)
        P.need(checkpoint(root, 2) == before, 'REDELIVERY')
        revision = 2
    else:
        raw = read_input('advance')
        verify(root, raw, os.environ['ADVANCE_PIN'], read_input('seed'), os.environ['SEED_PIN'])
        return
    raw = checkpoint(root, revision)
    with Path('checkpoint.json').open('xb') as f:
        f.write(raw)
    print(f'revision={revision} checkpoint_sha256={P.sha(raw)}')
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as f:
        f.write(f'pin={P.sha(raw)}\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('seed', 'advance', 'verify'))
    run(parser.parse_args().phase)
