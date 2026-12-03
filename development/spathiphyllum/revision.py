"""One counter/panel successor to preserved v1, synthetic development only.

The original v1 codec is unchanged. V2 is deliberately a one-transition
format, not a general growth or revision engine. A trusted core resource
root is required to reproduce every v2 snapshot from its exact v1 parent.
Structural seals do not authenticate the historical source or authorize use.
"""
import base64
from dataclasses import dataclass

from . import panel, preserved as P

SCHEMA = 'digest-centric-counter-panel-store/2'
SNAPSHOT = 'counter-panel-n9/2'


@dataclass(frozen=True)
class Proposal:
    archive_sha256: str
    source_snapshot_sha256: str
    artifact_sha256: str
    nonpanel_sha256: str
    preview_id: str
    represented: tuple[tuple[str, int], ...]
    outlined_bytes: bytes
    publication_authorized: bool = False

    def payload(self):
        """Only review bindings, not arbitrary counters, SVG or journal bodies."""
        return dict(preview_id=self.preview_id,
                    source_snapshot_sha256=self.source_snapshot_sha256,
                    artifact_sha256=self.artifact_sha256,
                    nonpanel_sha256=self.nonpanel_sha256)


def _build(source, core):
    P.need(core is not None, 'CORE_REQUIRED')
    P.check_snapshot(source)
    old = source['artifact']
    result = panel.transform(base64.b64decode(old['data'], validate=True),
                             expected=old['sha256'], history=source['history'],
                             candidates=source['candidates'], core=core)
    snapshot = P.strict(P.canon(source))
    snapshot.update(schema=SNAPSHOT, scope='COUNTER_PANEL_ONLY',
                    represented=source['candidates'].copy(),
                    artifact=dict(kind='counter-panel-outlined', data=base64.b64encode(result.svg).decode(),
                                  sha256=result.artifact_sha256, bytes=len(result.svg)),
                    report=dict(state=P.digest(source['state']), artifact=result.artifact_sha256,
                                represented=P.digest(source['candidates'])),
                    panel_proof=dict(source_snapshot_sha256=P.digest(source),
                                     source_artifact_sha256=result.source_sha256,
                                     nonpanel_sha256=result.nonpanel_sha256,
                                     changed=list(result.changed)))
    return snapshot


def _base(body):
    record = body['current']
    P.need(body['schema'] == P.SCHEMA and body['previous'] is None
           and body['pending'] is None and body['intent'] is None
           and record is not None and record['revision'] == 1, 'COUNTER_BASE')
    return record


def propose(raw, *, expected, work_id, preview_id, core):
    """Derive review material from exact, confirmed v1 rev1 bytes; no I/O to work."""
    P.hex_digest(expected)
    P.uid(work_id)
    P.uid(preview_id)
    P.need(type(raw) is bytes and P.sha(raw) == expected, 'CAS')
    body = P.decode(raw)
    P.need(body['work_id'] == work_id, 'WORK_ID')
    source = _base(body)['snapshot']
    result = _build(source, core)
    return Proposal(expected, P.digest(source), result['artifact']['sha256'],
                    result['panel_proof']['nonpanel_sha256'], preview_id,
                    tuple(sorted(result['represented'].items())),
                    base64.b64decode(result['artifact']['data'], validate=True))


def prepare(body, payload, core):
    """Re-derive candidate under the writer lock; caller cannot inject artifact."""
    P.exact(payload, 'preview_id source_snapshot_sha256 artifact_sha256 nonpanel_sha256')
    P.uid(payload['preview_id'])
    for key in ('source_snapshot_sha256', 'artifact_sha256', 'nonpanel_sha256'):
        P.hex_digest(payload[key])
    source = _base(body)['snapshot']
    P.need(P.digest(source) == payload['source_snapshot_sha256'], 'COUNTER_SOURCE')
    result = _build(source, core)
    P.need(result['artifact']['sha256'] == payload['artifact_sha256']
           and result['panel_proof']['nonpanel_sha256'] == payload['nonpanel_sha256'],
           'PANEL_BINDING')
    return result


def decode(raw, *, core=None):
    """Dispatch unchanged v1 or verify the exact v2 parent and successor.

    V2 never trusts a self-declared proof: regenerate the panel-only candidate
    from the preserved rev1 and compare the entire snapshot. No botanical
    generation. No v2->v3, arbitrary data update, or legacy writer fallback.
    """
    P.need(type(raw) is bytes and 0 < len(raw) <= P.LIMIT, 'JOURNAL_SIZE')
    env = P.strict(raw)
    P.exact(env, 'sha256 body')
    b = env['body']
    P.exact(b, 'schema work_id current previous pending intent')
    if b['schema'] == P.SCHEMA:
        return P.decode(raw)
    P.need(b['schema'] == SCHEMA and P.seal(b) == raw, 'SCHEMA_OR_SEAL')
    P.need(core is not None, 'CORE_REQUIRED')
    work = P.uid(b['work_id'])
    p, c, q = b['previous'], b['current'], b['pending']
    P.need(type(c) is dict, 'COUNTER_BASE')
    P.exact(c, 'revision parent snapshot receipt approval')
    if q is not None:
        P.need(p is None and c['revision'] == 1, 'COUNTER_STAGE')
        base, successor = c, q
        P.exact(q, 'snapshot receipt approval')
    else:
        P.need(p is not None and type(c['revision']) is int and c['revision'] == 2,
               'COUNTER_STAGE')
        base, successor = p, c
        P.need(c['parent'] == P.record_hash(base), 'COUNTER_PARENT')
    # Reuse the complete original decoder to check the unmodified rev1 record.
    P.decode(P.seal(dict(schema=P.SCHEMA, work_id=work, current=base,
                         previous=None, pending=None, intent=None)))
    P.need(base['revision'] == 1, 'COUNTER_BASE')
    snapshot = _build(base['snapshot'], core)
    P.need(P.canon(successor['snapshot']) == P.canon(snapshot), 'COUNTER_CONTINUITY')
    receipt = successor['receipt']
    P.exact(receipt, 'work_id base_sha256 snapshot_sha256 revision preview_id publication_authorized')
    P.uid(receipt['preview_id'])
    P.need(type(receipt['revision']) is int and receipt['publication_authorized'] is False
           and receipt == P.receipt_for(work, base, snapshot, 2, receipt['preview_id']),
           'COUNTER_RECEIPT')
    approval = successor['approval']
    if approval is not None:
        P.approval_check(approval, receipt)
    else:
        P.need(q is not None, 'COUNTER_APPROVAL')
    if b['intent'] is not None:
        P.need(approval is not None and b['intent'] == P.intent_for(successor), 'INTENT_CONFLICT')
    return b
