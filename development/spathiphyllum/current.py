"""Pure current-only selection adapted from G3b/R5/R6.

No filesystem access, renderer, HTTP, SVG serving, export or authority issuer.
Only select an already outlined artifact from exact captured journal bytes.
This verifies bindings, not source authenticity or SVG display safety.
"""
import base64
from dataclasses import dataclass

from . import preserved as P, revision as successor


@dataclass(frozen=True)
class Selection:
    work_id: str
    archive_sha256: str
    revision: int
    receipt_sha256: str
    artifact_sha256: str
    state_sha256: str
    represented_sha256: str
    represented: tuple[tuple[str, int], ...]
    outlined_bytes: bytes
    publication_authorized: bool = False


def select(raw, *, expected, work_id, revision, receipt_sha256,
           artifact_sha256, state_sha256, represented_sha256, core=None):
    """Resolve exact current; never pending/previous or an uncertain intent.

    The trusted caller supplies immutable captured bytes and reviewed bindings.
    A later journal change invalidates their use as a current selection; the
    caller must recheck the expected archive digest at the point of delivery.
    No re-render, repair, alternate selection or fallback is performed.
    """
    P.uid(work_id)
    P.need(type(revision) is int and revision >= 1, 'REVISION')
    for value in (expected, receipt_sha256, artifact_sha256,
                  state_sha256, represented_sha256):
        P.hex_digest(value)
    body = successor.decode(raw, core=core)
    P.need(P.sha(raw) == expected, 'CAS')
    P.need(body['work_id'] == work_id, 'WORK_ID')
    record = body['current']
    P.need(body['intent'] is None and record is not None, 'CURRENT_HOLD')
    snapshot = record['snapshot']
    actual = (record['revision'], P.digest(record['receipt']),
              snapshot['artifact']['sha256'], P.digest(snapshot['state']),
              P.digest(snapshot['represented']))
    P.need(actual == (revision, receipt_sha256, artifact_sha256,
                      state_sha256, represented_sha256), 'SELECTION_BINDING')
    return Selection(work_id, expected, *actual,
                     tuple(sorted(snapshot['represented'].items())),
                     base64.b64decode(snapshot['artifact']['data'], validate=True))
