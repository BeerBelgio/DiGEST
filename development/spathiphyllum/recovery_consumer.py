"""Incremental FC08 qualification without production credentials or writes."""
from dataclasses import dataclass
import re

from memory import instant, require
from operational_snapshot import decode, parse
from snapshot_provider import encode, fields, sha


@dataclass(frozen=True)
class Accepted:
    receipt: bytes
    svg: bytes

    @property
    def pin(self):
        return sha(self.receipt)


def artistic_input(doc):
    from .snapshot_garden import layout, panel

    # This is the data-dependent renderer input. Keep the rendered project
    # order, state and true collaboration signal, and the actual panel labels.
    projects = [(p['id'], p['state'], p['collaboration'] is True) for p, _ in layout(doc['projects'])]
    return dict(projects=projects, panel=panel(doc))


def receive(raw, pin, commit, *, last_good=None, last_good_pin=None, renderer=None, validator=decode,
            receipt_schema='digest-recovery-synthetic/1', garden_record=None, panel_transition=False):
    doc = validator(raw, pin)
    require(type(commit) is str and re.fullmatch('[a-f0-9]{40}', commit), 'snapshot commit')
    current = {'snapshot_sha256': pin, 'commit': commit, 'cutoff': doc['cutoff'],
               'source_cutoffs': [[s['source_id'], s['kind'], s['cutoff']] for s in doc['sources']]}
    inputs = artistic_input(doc)
    if garden_record is not None:
        from .patrimony_cycle import PANEL_FORMAT, display, needs_layout_upgrade
        inputs['panel'] = display(doc, garden_record)
        inputs['panel_format'] = PANEL_FORMAT
        current['panel_format'] = PANEL_FORMAT
        current['census'] = garden_record['observation_sha256']
    artistic = sha(encode(inputs))
    require((last_good is None) == (last_good_pin is None), 'last-good authority missing')
    if last_good is not None:
        previous = parse(last_good.receipt, last_good_pin)
        fields(previous, 'schema processed represented artistic_sha256 svg_sha256')
        require(previous['schema'] == receipt_schema and
                previous['svg_sha256'] == sha(last_good.svg), 'last-good integrity')
        observed = previous['processed']
        a = {(r, k): instant(t) for r, k, t in observed['source_cutoffs']}
        b = {(r, k): instant(t) for r, k, t in current['source_cutoffs']}
        require(a.keys() == b.keys() and all(b[k] >= a[k] for k in a), 'stale or changed scope')
        if pin == observed['snapshot_sha256']:
            if not panel_transition:
                require(current == observed, 'snapshot origin conflict')
                return 'REPLAY', last_good
            require(current['cutoff'] == observed['cutoff'] and a == b
                    and (current.get('census') != observed.get('census')
                         or (garden_record is not None and needs_layout_upgrade(observed))),
                    'invalid panel transition')
        else:
            require(instant(current['cutoff']) > instant(observed['cutoff']), 'stale or conflicting cutoff')
        if artistic == previous['artistic_sha256']:
            receipt = dict(previous, processed=current)
            return 'ARTISTIC_NOOP', Accepted(encode(receipt), last_good.svg)
    if renderer is None:
        from .snapshot_garden import render_doc
        renderer = render_doc
    svg = renderer(doc)[0]
    new = encode(dict(schema=receipt_schema, processed=current, represented=current,
                      artistic_sha256=artistic, svg_sha256=sha(svg)))
    return 'RENDERED', Accepted(new, svg)
