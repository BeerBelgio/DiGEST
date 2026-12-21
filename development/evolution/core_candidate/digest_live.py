"""D2 local synthetic LIVE transactions; process memory only, no disk or network.

Trusted Python caller. A review identifier binds intent to exact bytes; it is
not authentication. One work/renderer per instance. Persistence is D3.
"""
from dataclasses import dataclass, replace
from threading import Lock
from uuid import uuid4
import digest_session as d

MAX_SVG = 6_000_000  # same bound used by the original runtime bundle reader
MAX_STATE = d.MAX_BYTES


class Conflict(ValueError):
    """Stale or incompatible transaction; no change to confirmed LIVE."""


def _id():
    return uuid4().hex


def _revision(n):
    if type(n) is not int or n < 0:
        raise ValueError('Expected nonnegative integer revision')
    return n


def _text(s):
    if type(s) is not str:
        raise ValueError('Expected string identifier or digest')
    return s


@dataclass(frozen=True, slots=True)
class _Draft:
    revision: int
    base: int
    session: bytes
    sha256: str
    renderer: str
    e1_metadata: bytes | None = None


@dataclass(frozen=True, slots=True)
class _Preview:
    id: str
    draft: _Draft
    svg: bytes
    state: bytes | None
    target: bytes | None
    receipt: bytes
    receipt_sha256: str
    approval: str | None = None


@dataclass(frozen=True, slots=True)
class _Live:
    revision: int
    id: str
    parent: str | None
    preview: _Preview
    confirm_key: tuple
    receipt: bytes


@dataclass(frozen=True, slots=True)
class _Work:
    draft_revision: int = 0
    draft: _Draft | None = None
    pending: _Preview | None = None
    live: _Live | None = None


def _json(raw):
    return None if raw is None else d.contract.strict_load(raw)


def _continuity(doc, live, historical=None):
    """Only continue the current lineage; a different work needs a new instance."""
    if live is None:
        if doc['engine']['renderer']=='centric-evolution-b':
            if historical is None and doc['anchor']!={'kind':'none'}:
                raise Conflict('Centric root requires no anchor')
            if historical is not None and d.canonical(doc)!=historical['session']:
                raise Conflict('Historical Centric draft changed')
        return
    p = live.preview
    if doc['engine']['renderer'] != p.draft.renderer:
        raise Conflict('Renderer change requires a separate work')
    if p.draft.renderer in ('studio37','centric-evolution-b'):
        expected = d.make_anchor(_json(p.target), _json(p.state))
        if d.canonical(doc['anchor']) != d.canonical(expected):
            raise Conflict('Anchor must match the confirmed input and memory')


def _artifact(p):
    return {'preview_id': p.id, 'svg': p.svg, 'state': _json(p.state),
            'input': _json(p.target), 'receipt': _json(p.receipt),
            'receipt_sha256': p.receipt_sha256}


def _snapshot(live):
    if live is None:
        return None
    return {**_artifact(live.preview), 'session': live.preview.draft.session,
            'revision': live.revision, 'commit_id': live.id, 'parent_commit_id': live.parent,
            'commit_receipt': _json(live.receipt), 'commit_receipt_sha256': d.digest(live.receipt)}


@dataclass(frozen=True, slots=True)
class PreparedConfirmation:
    """Opaque in-process capability; no durable or authentication semantics."""
    _owner: object
    _before: _Work
    _after: _Work

    def snapshot(self):
        """Detached approved snapshot; caller must persist before adoption."""
        return _snapshot(self._after.live)



class LiveWork:
    """Bounded, serial in-process compare-and-set. No persistent guarantees."""
    def __init__(self):
        self._id = _id()
        self._lock = Lock()
        self._work = _Work()
        self._origin_intent_sha256 = None
        self._e1_enabled = False
        self._e1_floor = None
        self._e2a_fork_source = None
        self._e2b_pin = None

    def _base(self, live_revision, draft_revision):
        w = self._work
        if (_revision(live_revision), _revision(draft_revision)) != (w.live.revision if w.live else 0, w.draft_revision):
            raise Conflict('Revision changed; fetch current status')
        return w

    def status(self):
        with self._lock:
            w = self._work
            return {'work_id': self._id, 'live_revision': w.live.revision if w.live else 0,
                    'draft_revision': w.draft_revision, 'has_draft': w.draft is not None,
                    'pending_preview_id': w.pending.id if w.pending else None,
                    'reviewed': bool(w.pending and w.pending.approval)}

    def current(self):
        with self._lock:
            return _snapshot(self._work.live)

    def stage(self, data, *, expected_sha256, live_revision, draft_revision):
        """Import/edit an explicit canonical D1 draft; never promote on import."""
        with self._lock:
            if self._e1_enabled:
                raise Conflict('E1 work requires explicit bound source stage')
            w = self._base(live_revision, draft_revision)
            return self._stage(w, data, expected_sha256, live_revision)

    def _stage(self, w, data, expected_sha256, live_revision, metadata=None):
        doc = d.load(data, expected_sha256=expected_sha256)
        _continuity(doc, w.live, self._e2a_fork_source)
        draft = _Draft(w.draft_revision + 1, live_revision, data,
                       d.digest(data), doc['engine']['renderer'], metadata)
        result = {'draft_revision': draft.revision, 'live_revision': draft.base,
                  'session_sha256': draft.sha256, 'renderer': draft.renderer}
        self._work = replace(w, draft_revision=draft.revision, draft=draft, pending=None)
        return result

    def stage_e1(self, *, live_revision, draft_revision, **source):
        """Explicit synthetic-only E1 proposal. No disk or confirmed watermark update."""
        import digest_e1_binding as e
        with self._lock:
            if self._e2b_pin is not None or not self._e1_enabled or self._origin_intent_sha256 is None:
                raise Conflict('Explicit E1 Genesis required')
            w = self._base(live_revision, draft_revision)
            if (self._e1_floor is not None or self._e2a_fork_source is not None) and w.live is None:
                raise Conflict('First E1 fork draft is fixed; review historical revision')
            previous = None if w.live is None else _json(w.live.preview.receipt)['e1_binding']
            if self._e1_floor is not None and w.live.revision==1:previous=self._e1_floor
            data, metadata = e.prepare(previous, **source)
            return self._stage(w, data, d.digest(data), live_revision, metadata)

    def stage_e2a(self, *, live_revision, draft_revision, **source):
        """Explicit manual Studio37 proposal on an E1 root or confirmed historical fork; no implicit upgrade."""
        import digest_stateful_binding as e
        with self._lock:
            if self._e2b_pin is not None or not self._e1_enabled or self._origin_intent_sha256 is None or self._e1_floor is not None:
                raise Conflict('Explicit E1 root required; stateful fork HOLD')
            w = self._base(live_revision, draft_revision)
            if self._e2a_fork_source is not None and w.live is None:
                raise Conflict('First historical fork draft is fixed')
            data, metadata = e.prepare(_snapshot(w.live), **source)
            return self._stage(w, data, d.digest(data), live_revision, metadata)

    def stage_e2b(self, *, live_revision, draft_revision, **source):
        import digest_mapping_binding as m
        with self._lock:
            if self._e2b_pin is None:raise Conflict('Explicit fixed mapping Genesis required')
            w=self._base(live_revision,draft_revision)
            if self._e2a_fork_source is not None and w.live is None:raise Conflict('First historical fork draft is fixed')
            data,metadata=m.prepare(_snapshot(w.live),expected_pin=self._e2b_pin,**source)
            return self._stage(w,data,d.digest(data),live_revision,metadata)

    def preview(self, *, live_revision, draft_revision):
        """Render exact draft once. A valid new attempt invalidates previous approval."""
        with self._lock:
            w = self._base(live_revision, draft_revision)
            if w.draft is None:
                raise Conflict('No draft')
            draft = w.draft
            # Even a failed new render cannot leave an older approval usable.
            self._work = replace(w, pending=None)
            w = self._work
            doc = d.load(draft.session, expected_sha256=draft.sha256)
            _continuity(doc, w.live, self._e2a_fork_source)
            historical = self._e2a_fork_source if w.live is None else None
            if historical is not None:
                if draft.session != historical['session']:raise Conflict('Historical fork draft changed')
                r = {'svg':historical['svg'],'state':historical['state'],'receipt':historical['receipt']['d1_receipt']}
            else:
                r = d.preview(draft.session, expected_sha256=draft.sha256)
            svg = r['svg']
            if type(svg) is not bytes or not 0 < len(svg) <= MAX_SVG:
                raise ValueError('Invalid or oversized preview output')
            state = None if r['state'] is None else d.canonical(r['state'])
            if state is not None and len(state) > MAX_STATE:
                raise ValueError('Oversized preview state')
            target = None
            expected = {'schema': 'digest-lab-preview/0.1', 'session_sha256': draft.sha256,
                        'mapping_session_sha256': d.digest(d.canonical(doc['mapping_session'])),
                        'svg_sha256': d.digest(svg), 'state_sha256': None if state is None else d.digest(state),
                        'renderer': draft.renderer, 'publication_authorized': False}
            if draft.renderer == 'centric-evolution-b':
                import centric_session as c
                plan=d.plan(draft.session,expected_sha256=draft.sha256)
                target=d.canonical(plan['input'])
                c.check_result(doc,r['state'])
                expected.update({k:plan['receipt'][k] for k in ('anchor_sha256','input_sha256','previous_state_sha256')})
            elif draft.renderer == 'studio37':
                plan = d.plan(draft.session, expected_sha256=draft.sha256)
                target = d.canonical(plan['input'])
                d.check_state(plan['input'], r['state'])
                expected.update({k: plan['receipt'][k] for k in ('anchor_sha256', 'input_sha256', 'previous_state_sha256')})
            elif state is not None:
                raise ValueError('Stateless preview unexpectedly has memory')
            if d.canonical(r['receipt']) != d.canonical(expected):
                raise ValueError('D1 preview receipt mismatch')
            pid = _id()
            extra = {}
            if self._e1_enabled:
                import digest_e1_binding as e
                if draft.e1_metadata is None: raise Conflict('Missing E1 metadata')
                if self._e2b_pin is not None:
                    import digest_mapping_binding as m
                    if historical is not None:
                        extra['e1_binding']=m.fork_binding(historical)
                        m.validate(extra['e1_binding'],draft.session,svg,expected,state=r['state'],base_revision=draft.base)
                    else:extra['e1_binding']=m.bind(draft.e1_metadata,draft.session,svg,expected,state=r['state'],base_revision=draft.base)
                    m.check_pin(extra['e1_binding'],self._e2b_pin)
                elif draft.renderer == 'studio37':
                    import digest_stateful_binding as sb
                    if historical is not None:
                        extra['e1_binding']=sb.fork_binding(historical)
                        sb.validate(extra['e1_binding'],draft.session,svg,expected,state=r['state'],base_revision=draft.base)
                    else:
                        extra['e1_binding'] = sb.bind(draft.e1_metadata, draft.session, svg, expected, state=r['state'], base_revision=draft.base)
                else:
                    extra['e1_binding'] = e.bind(draft.e1_metadata, draft.session, svg, expected)
            receipt = d.canonical({'schema': ('digest-local-preview/0.3' if self._e1_enabled else 'digest-local-preview/0.2' if self._origin_intent_sha256 is not None else 'digest-local-preview/0.1'), 'work_id': self._id,
                                   'preview_id': pid, 'base_live_revision': draft.base,
                                   'draft_revision': draft.revision, 'd1_receipt': expected,
                                   'publication_authorized': False,
                                   **self._origin_fields(w), **extra})
            pending = _Preview(pid, draft, svg, state, target, receipt, d.digest(receipt))
            result = _artifact(pending)
            self._work = replace(w, pending=pending)
            return result

    def _origin_fields(self, w):
        if self._origin_intent_sha256 is None:
            return {}
        first = None
        if w.live is not None:
            first = (d.digest(w.live.receipt) if w.live.revision == 1 else
                     _json(w.live.preview.receipt)['origin_binding']['first_commit_receipt_sha256'])
        return {'origin_binding': {'intent_sha256': self._origin_intent_sha256,
                                   'first_commit_receipt_sha256': first}}

    def _match(self, w, preview_id, receipt_sha256):
        p = w.pending
        if p is None or (_text(preview_id), _text(receipt_sha256)) != (p.id, p.receipt_sha256):
            raise Conflict('Preview or receipt is stale/incorrect')
        if p.draft != w.draft:
            raise Conflict('Draft changed')
        return p

    def review(self, *, preview_id, receipt_sha256, live_revision, draft_revision):
        """Explicit approval of exact preview bytes; no rendering or LIVE mutation."""
        with self._lock:
            w = self._base(live_revision, draft_revision)
            p = self._match(w, preview_id, receipt_sha256)
            approved = p if p.approval else replace(p, approval=_id())
            result = {'approval_id': approved.approval, 'preview_id': p.id,
                      'receipt_sha256': p.receipt_sha256, 'live_revision': live_revision,
                      'draft_revision': draft_revision}
            self._work = replace(w, pending=approved)
            return result

    def confirm(self, *, preview_id, receipt_sha256, approval_id, live_revision, draft_revision):
        """Confirm reviewed artifact without rerender. Last exact retry is idempotent."""
        key = (_text(preview_id), _text(receipt_sha256), _text(approval_id),
               _revision(live_revision), _revision(draft_revision))
        with self._lock:
            w = self._work
            if w.live is not None and w.live.confirm_key == key:
                return _snapshot(w.live)
            w = self._base(live_revision, draft_revision)
            p = self._match(w, preview_id, receipt_sha256)
            if p.approval is None or p.approval != approval_id:
                raise Conflict('Exact review approval required')
            parent = w.live.id if w.live else None
            commit_id = _id()
            receipt = d.canonical({'schema': 'digest-local-commit/0.1', 'work_id': self._id,
                                   'commit_id': commit_id, 'parent_commit_id': parent,
                                   'revision': live_revision + 1, 'base_live_revision': live_revision,
                                   'draft_revision': draft_revision, 'approval_id': approval_id,
                                   'preview_id': p.id, 'preview_receipt_sha256': p.receipt_sha256,
                                   'session_sha256': p.draft.sha256, 'svg_sha256': d.digest(p.svg),
                                   'state_sha256': None if p.state is None else d.digest(p.state),
                                   'publication_authorized': False})
            live = _Live(live_revision + 1, commit_id, parent, p, key, receipt)
            result = _snapshot(live)
            # Single replacement under lock; no file IO or partial multi-object write.
            self._work = replace(w, draft=None, pending=None, live=live)
            return result

    def prepare_confirmation(self, **approval):
        """Prepare without mutating this work; existing confirm checks unchanged."""
        with self._lock:
            before = self._work
            proposal = LiveWork()
            proposal._id = self._id
            proposal._origin_intent_sha256 = self._origin_intent_sha256
            proposal._e1_enabled = self._e1_enabled
            proposal._work = before
            proposal.confirm(**approval)
            return PreparedConfirmation(self, before, proposal._work)

    def _prepared_base(self, prepared):
        if (type(prepared) is not PreparedConfirmation or prepared._owner is not self
                or self._work is not prepared._before):
            raise Conflict('Prepared confirmation is stale or belongs to another work')

    def adopt_confirmation(self, prepared):
        """Adopt only the exact prepared state. Caller must establish durability."""
        with self._lock:
            self._prepared_base(prepared)
            result = prepared.snapshot()
            self._work = prepared._after
            return result

    def discard_confirmation(self, prepared):
        """Explicit unsuccessful save resolution; retain last-good LIVE."""
        with self._lock:
            self._prepared_base(prepared)
            self._work = replace(self._work, draft=None, pending=None)

    @classmethod
    def from_validated_snapshot(cls, snapshot):
        """Hydrate trusted snapshot AFTER full external archive validation.

        Not an import validator. Caller must validate identity, schema, receipts,
        digests, lineage and state with the persistence contract before calling.
        No rendering; restores only last committed draft revision and retry key.
        """
        c, p = snapshot['commit_receipt'], snapshot['receipt']
        draft = _Draft(c['draft_revision'], c['base_live_revision'], snapshot['session'],
                       c['session_sha256'], p['d1_receipt']['renderer'])
        pending = _Preview(snapshot['preview_id'], draft, snapshot['svg'],
                           None if snapshot['state'] is None else d.canonical(snapshot['state']),
                           None if snapshot['input'] is None else d.canonical(snapshot['input']),
                           d.canonical(p), snapshot['receipt_sha256'], c['approval_id'])
        key = (c['preview_id'], c['preview_receipt_sha256'], c['approval_id'],
               c['base_live_revision'], c['draft_revision'])
        live = _Live(snapshot['revision'], snapshot['commit_id'], snapshot['parent_commit_id'],
                     pending, key, d.canonical(c))
        w = cls()
        w._id = c['work_id']
        w._e1_enabled = 'e1_binding' in p
        if w._e1_enabled:
            import digest_mapping_binding as m
            bound=p['e1_binding']
            if bound.get('schema') in m.SCHEMAS:w._e2b_pin=m.pin(bound['preset'],bound['dataset']['source']['instance'])
        if 'origin_binding' in p:
            w._origin_intent_sha256 = p['origin_binding']['intent_sha256']
        w._work = _Work(draft_revision=draft.revision, live=live)
        if w.current() != snapshot:
            raise ValueError('Hydration mismatch')
        return w
