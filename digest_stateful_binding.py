"""E2a-C1 experimental manual Studio37 binding. No renderer or source IO changes.
Only the pinned E2a mapping; source revision/time and real inputs are out of scope.
Hashes bind exact artifacts, not authentication or proof of rendering.
"""
from copy import deepcopy
import chronicle_adapter as c
import digest_ingress as i
import digest_session as d

SCHEMA = 'digest-e1-binding/0.2-stateful-experimental'
FORK_SCHEMA = 'digest-e1-binding/0.3-stateful-fork-experimental'
EVIDENCE = 'digest-stateful-evidence/0.1-experimental'
TEMPLATE_SHA = 'be062832d02d3808475dadce4feed4d2e36b4f032cdbebeb0e9f3b822c54ca89'


def template():
    return d.load((d.ROOT / 'evidence/studio37-t0.json').read_bytes(), expected_sha256=TEMPLATE_SHA)


def dataset(level, source_instance):
    c.check(level is not None, 'Missing input: HOLD Studio37, not zero')
    return i.manual([i.metric('activity', 'Synthetic level', 'units', level, 'MANUAL_SYNTHETIC')], instance=source_instance)


def _mapping(t, level):
    m = deepcopy(t['mapping_session'])
    for row in m['dataset']['metrics']:
        if row['id'] == 'activity':
            row.update(value=level, unit='units', label='Synthetic level')
    m['timeline']['tick'] = 0
    m['timeline']['rates'] = {k: 0 for k in m['timeline']['rates']}
    return m


def _interpret(level, anchor, base_revision):
    if base_revision == 0:
        return 'INITIAL'
    old = anchor['input']['nuclei'][0]['observed']
    c.check(level != old, 'Unchanged synthetic level: HOLD')
    return 'EXPLICIT_CORRECTION' if level < old else 'OBSERVED'


def prepare(current, *, source_instance, level, interpret_correction=False):
    """Explicit draft only; fixed mapping and exact confirmed state anchor."""
    c.check(type(interpret_correction) is bool, 'Explicit boolean interpretation required')
    view = dataset(level, source_instance)
    t = template()
    if current is None:
        anchor = t['anchor']; base = 0
    else:
        b = current['receipt']['e1_binding']
        c.check(b['schema'] in (SCHEMA, FORK_SCHEMA) and b['dataset']['source'] == view['source'], 'Source or binding change requires separate work')
        anchor = d.make_anchor(current['input'], current['state']); base = current['revision']
    mode = _interpret(level, anchor, base)
    c.check(interpret_correction == (mode == 'EXPLICIT_CORRECTION'), 'Correction requires explicit interpretation; no spurious correction')
    return d.build(_mapping(t, level), anchor), c.canonical({'dataset': view, 'watermark': None, 'interpretation': mode})


def _validate_metadata(meta, session, base_revision):
    c.shaped(meta, 'dataset', 'watermark', 'interpretation')
    c.check(type(base_revision) is int and base_revision >= 0, 'Invalid base revision')
    view = i.validate_dataset(meta['dataset']); source = view['source']
    c.check(len(view['metrics']) == 1 and source['type'] == 'manual-synthetic' and meta['watermark'] is None, 'Manual synthetic only')
    level = view['metrics'][0]['value']
    c.check(view == dataset(level, source['instance']), 'Unexpected synthetic mapping dataset')
    t = template(); doc = d.load(session, expected_sha256=d.digest(session)); anchor = doc['anchor']
    c.check(doc['engine']['renderer'] == 'studio37', 'Studio37 required')
    if base_revision == 0:
        c.check(anchor == t['anchor'], 'Pinned genesis anchor required')
    else:
        # Even after earlier records age out, only the one approved input slot
        # can vary. The adjacent record check still proves the exact anchor.
        baseline = d.build(_mapping(t, anchor['input']['nuclei'][0]['observed']), t['anchor'])
        expected = d.plan(baseline, expected_sha256=d.digest(baseline))['input']
        c.check(anchor['input'] == expected, 'Unexpected anchor input')
    c.check(meta['interpretation'] == _interpret(level, anchor, base_revision), 'Invalid interpretation')
    c.check(session == d.build(_mapping(t, level), anchor), 'Dataset/session mismatch')
    return doc


def _receipt(meta, session, svg, d1_receipt, state, base_revision):
    doc = _validate_metadata(meta, session, base_revision)
    plan = d.plan(session, expected_sha256=d.digest(session))
    c.check(type(svg) is bytes and 0 < len(svg) <= 6_000_000, 'Invalid SVG bytes')
    d.check_state(plan['input'], state)
    _, _, evidence, phases, _ = d.contract.validate(plan['input'])
    # Verify the original monotone policy without calling the renderer. These
    # are transport invariants, not a second artistic implementation.
    for key, row in state['projects'].items():
        old = plan['previous']['projects'][key]
        c.check(row['evidence_peak'] == max(old['evidence_peak'], evidence[key]['observed']) and
                row['cycle_peak'] == max(old['cycle_peak'], evidence[key]['cycles']) and
                row['maturity'] == max(old['maturity'], d.PHASE_MATURITY[phases[key]]), 'State transition mismatch')
    expected = {**plan['receipt'], 'schema': 'digest-lab-preview/0.1',
                'mapping_session_sha256': d.digest(d.canonical(doc['mapping_session'])),
                'svg_sha256': d.digest(svg), 'state_sha256': d.digest(d.canonical(state))}
    c.check(d.canonical(expected) == d.canonical(d1_receipt), 'Stateful artifact receipt mismatch')
    return c.canonical({'schema': EVIDENCE, 'metadata': meta, 'base_live_revision': base_revision,
                        'renderer_receipt': expected, 'publication_authorized': False})


def bind(metadata, session, svg, d1_receipt, *, state, base_revision):
    meta = c.decode(metadata)
    raw = _receipt(meta, session, svg, d1_receipt, state, base_revision)
    return {'schema': SCHEMA, **meta, 'evidence_sha256': c.sha(raw), 'publication_authorized': False}


def validate(binding, session, svg, d1_receipt, *, state, base_revision):
    if binding.get('schema') == FORK_SCHEMA:
        return validate_fork(binding, session, svg, d1_receipt, state=state, base_revision=base_revision)
    c.shaped(binding, 'schema', 'dataset', 'watermark', 'interpretation', 'evidence_sha256', 'publication_authorized')
    c.check(binding['schema'] == SCHEMA and binding['publication_authorized'] is False, 'Stateful binding schema')
    meta = {k: binding[k] for k in ('dataset', 'watermark', 'interpretation')}
    raw = _receipt(meta, session, svg, d1_receipt, state, base_revision)
    c.check(binding['evidence_sha256'] == c.sha(raw), 'Stateful evidence integrity')
    return raw


# First fork revision is a reviewed exact copy of the selected historical
# artifact, not a new rendering and not a transition from a zero anchor.
def historical_binding(binding):
    return {**{k:binding[k] for k in ('dataset','watermark','interpretation','publication_authorized')},
            'schema':SCHEMA,'evidence_sha256':binding['historical_evidence_sha256']}


def fork_binding(snapshot):
    old=snapshot['receipt']['e1_binding']
    c.check(old['schema']==SCHEMA,'Only root stateful source supported')
    meta={**old,'schema':FORK_SCHEMA,'source_revision':snapshot['revision'],
          'historical_evidence_sha256':old['evidence_sha256']}
    meta.pop('evidence_sha256')
    return {**meta,'evidence_sha256':c.sha(c.canonical(meta))}


def validate_fork(binding, session, svg, d1_receipt, *, state, base_revision):
    c.shaped(binding,'schema','dataset','watermark','interpretation','evidence_sha256','publication_authorized','source_revision','historical_evidence_sha256')
    n=binding['source_revision']
    c.check(base_revision==0 and type(n) is int and n>0 and binding['publication_authorized'] is False,'Historical fork is first revision only')
    validate(historical_binding(binding),session,svg,d1_receipt,state=state,base_revision=n-1)
    raw=c.canonical({k:v for k,v in binding.items() if k!='evidence_sha256'})
    c.check(c.sha(raw)==binding['evidence_sha256'],'Fork binding digest')
    return raw


PEAK_KEYS=('evidence_peak','cycle_peak','maturity')
def floor(state):
    return {k:{p:row[p] for p in PEAK_KEYS} for k,row in state['projects'].items()}


def validate_floor(f):
    keys=template()['anchor']['state']['projects']
    c.check(type(f) is dict and set(f)==set(keys),'Artistic floor projects')
    for row in f.values():
        c.shaped(row,*PEAK_KEYS)
        n,cy,m=(row[k] for k in PEAK_KEYS)
        c.check(type(n) is int and type(cy) is int and 0<=cy<=n<=10**9 and type(m) in (int,float) and m in d.PHASE_MATURITY.values(),'Artistic floor values')


def check_floor(old,new):
    validate_floor(old);validate_floor(new)
    c.check(all(new[k][p]>=v for k,row in old.items() for p,v in row.items()),'Observed artistic memory regression')


def observed_follows(old,new,gap):
    x,y=old['receipt']['e1_binding'],new['receipt']['e1_binding']
    c.check(type(gap) is int and gap>0 and x['dataset']['source']==y['dataset']['source'],'Stateful source continuity')
    anchor=d.load(new['session'],expected_sha256=d.digest(new['session']))['anchor']
    check_floor(floor(old['state']),floor(anchor['state']))
