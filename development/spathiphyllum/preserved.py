"""Preserved journal v1 codec; structural checks, not admission authority.
Derived from the qualified G3b APPLICATION format. No I/O or real bindings.
"""
import base64
import hashlib
import json
import math
import re

SCHEMA = 'digest-centric-preserved-store/1'
LIMIT = 32 * 1024 * 1024
LABELS = frozenset('PROJECTS BUILDS COMMITS MERGES RELEASES ACTIVITIES REVISIONS'.split()) | {'TEST SESSIONS'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def exact(obj, keys):
    need(type(obj) is dict and set(obj) == set(keys.split()), 'SHAPE')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def digest(obj):
    return sha(canon(obj))


def seal(body):
    return canon({'body': body, 'sha256': digest(body)})


def strict(raw):
    def pairs(items):
        obj = dict(items)
        need(len(obj) == len(items), 'DUPLICATE_KEY')
        return obj

    def number(token):
        value = float(token)
        need(math.isfinite(value), 'NONFINITE')
        return value

    return json.loads(raw, object_pairs_hook=pairs, parse_float=number, parse_constant=number)


def uid(value):
    need(type(value) is str and re.fullmatch('[a-f0-9]{32}', value), 'IDENTITY')
    return value


def hex_digest(value):
    need(type(value) is str and re.fullmatch('[a-f0-9]{64}', value), 'DIGEST')


def values(obj):
    need(type(obj) is dict and set(obj) == LABELS, 'LABELS')
    need(all(type(v) is int and 0 <= v < 2**63 for v in obj.values()), 'VALUES')


def check_snapshot(s):
    exact(s, 'n schema authority history candidates represented artifact state report scope')
    need(s['schema'] == 'preserved-n9/1' and type(s['n']) is int and s['n'] == 9, 'N9')
    exact(s['authority'], 'decision plan crosswalk r1b ag04 b2 coverage rollback')
    for h in s['authority'].values():
        hex_digest(h)
    need(s['scope'] == 'PRESERVE_R1b', 'DISPOSITION')
    for k in ('history', 'candidates', 'represented'):
        values(s[k])
    need(s['represented'] == s['history'], 'PANEL')
    rows = s['state']
    need(type(rows) is list and len(rows) == 9, 'ROSTER')
    for i, row in enumerate(rows):
        exact(row, 'pid namespace phase evidence_peak cycle_peak biomass maturity quality anchor geometry')
        need(type(row['pid']) is int and row['pid'] == i, 'PID')
        need(type(row['namespace']) is str and row['namespace'] and row['namespace'] != 'lab-nucleus-09', 'NAMESPACE')
        need(all(row[k] is not None for k in ('phase', 'evidence_peak', 'cycle_peak', 'biomass', 'maturity', 'anchor', 'geometry')), 'MISSING_STATE')
        for k in ('evidence_peak', 'cycle_peak', 'biomass', 'maturity'):
            need(type(row[k]) in (int, float) and 0 <= row[k] < 2**63, 'MEMORY_VALUE')
        need(type(row['anchor']) is list and len(row['anchor']) == 2 and all(type(v) in (int, float) and abs(v) <= 20000 for v in row['anchor']), 'ANCHOR')
    need(len({r['namespace'] for r in rows}) == 9, 'NAMESPACE')
    a = s['artifact']
    exact(a, 'kind data sha256 bytes')
    need(a['kind'] == 'historical-outlined', 'ARTIFACT_KIND')
    need(type(a['data']) is str and len(a['data']) <= 4 * (((4 << 20) + 2) // 3), 'ARTIFACT_SIZE')
    raw = base64.b64decode(a['data'], validate=True)
    need(type(a['bytes']) is int and 0 < len(raw) == a['bytes'] <= 4 << 20 and sha(raw) == a['sha256'], 'ARTIFACT_DIGEST')
    exact(s['report'], 'state artifact represented')
    need(s['report'] == {'state': digest(rows), 'artifact': sha(raw), 'represented': digest(s['represented'])}, 'REPORT_LINK')


def record_hash(record):
    return None if record is None else digest(record)


def receipt_for(work, base, snapshot, revision, preview_id):
    return dict(work_id=work, base_sha256=record_hash(base), snapshot_sha256=digest(snapshot),
                revision=revision, preview_id=preview_id, publication_authorized=False)


def approval_check(a, receipt):
    exact(a, 'approval_id receipt_sha256')
    uid(a['approval_id'])
    need(a['receipt_sha256'] == digest(receipt), 'APPROVAL')


def intent_for(q):
    return {'receipt': digest(q['receipt']), 'approval': digest(q['approval'])}


def decode(raw):
    need(type(raw) is bytes and 0 < len(raw) <= LIMIT, 'JOURNAL_SIZE')
    env = strict(raw)
    exact(env, 'sha256 body')
    b = env['body']
    need(seal(b) == raw, 'SEAL')
    exact(b, 'schema work_id current previous pending intent')
    need(b['schema'] == SCHEMA, 'SCHEMA')
    work = uid(b['work_id'])
    p, c, q = b['previous'], b['current'], b['pending']
    for r in (p, c):
        if r is None:
            continue
        exact(r, 'revision parent snapshot receipt approval')
        need(type(r['revision']) is int and r['revision'] >= 1, 'REVISION')
        check_snapshot(r['snapshot'])
        receipt = r['receipt']
        exact(receipt, 'work_id base_sha256 snapshot_sha256 revision preview_id publication_authorized')
        uid(receipt['preview_id'])
        need(type(receipt['revision']) is int and receipt['publication_authorized'] is False, 'RECEIPT')
        need(receipt == dict(work_id=work, base_sha256=r['parent'], snapshot_sha256=digest(r['snapshot']), revision=r['revision'], preview_id=receipt['preview_id'], publication_authorized=False), 'RECEIPT')
        approval_check(r['approval'], receipt)
        if r['revision'] == 1:
            need(r['parent'] is None, 'PARENT')
        else:
            hex_digest(r['parent'])
    if p is None:
        need(c is None or c['revision'] == 1, 'HISTORY')
    else:
        need(c is not None and c['revision'] == p['revision'] + 1 and c['parent'] == record_hash(p), 'HISTORY')
        need(canon(p['snapshot']) == canon(c['snapshot']), 'CONTINUITY')
    if q is not None:
        exact(q, 'snapshot receipt approval')
        check_snapshot(q['snapshot'])
        need(c is None or canon(q['snapshot']) == canon(c['snapshot']), 'CONTINUITY')
        receipt = q['receipt']
        exact(receipt, 'work_id base_sha256 snapshot_sha256 revision preview_id publication_authorized')
        uid(receipt['preview_id'])
        need(type(receipt['revision']) is int and receipt['publication_authorized'] is False, 'PENDING_LINK')
        need(receipt == receipt_for(work, c, q['snapshot'], 1 if c is None else c['revision'] + 1, receipt['preview_id']), 'PENDING_LINK')
        if q['approval'] is not None:
            approval_check(q['approval'], receipt)
    if b['intent'] is not None:
        need(any(intent_for(x) == b['intent'] for x in (q, c) if x and x['approval'] is not None), 'INTENT_CONFLICT')
    return b
