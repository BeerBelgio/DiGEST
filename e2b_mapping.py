"""E2b-R1 author mapping experiment; pure plans, no persistence, no real sources."""
from copy import deepcopy
import chronicle_adapter as c
import digest_ingress as ingress
import digest_session as d
import mapping_lab as mapping

SCHEMA = 'digest-author-mapping/0.1-experimental'
PLAN = 'digest-author-mapping-plan/0.1-experimental'
MAX_PRESET_BYTES = 64 * 1024


def compile_plan(dataset, preset, *, anchor=None):
    """Explicit unit labels and exclusions; one source per target, integer linear gain.
    Author mapping is an interpretation, not a physical unit conversion.
    Returns a detached, canonicalizable report and optional D1 session bytes.
    """
    view = ingress.validate_dataset(dataset)
    source = view['source']
    c.check(source['type'] == 'manual-synthetic' and view == ingress.manual(view['metrics'], instance=source['instance']), 'Only canonical manual synthetic data')
    p = deepcopy(preset)
    c.shaped(p, 'schema', 'id', 'revision', 'renderer', 'rules', 'excluded')
    c.check(p['schema'] == SCHEMA, 'Mapping schema')
    c.ident(p['id'], r'[a-z][a-z0-9-]{0,23}')
    c.check(type(p['revision']) is int and 1 <= p['revision'] <= 10**9, 'Mapping revision')
    renderer = p['renderer']; c.check(renderer in ('signal-bars','studio37'), 'Renderer')
    allowed = mapping.targets(renderer)
    rows = {r['id']:r for r in view['metrics']}
    rules = p['rules']; excluded = p['excluded']
    c.check(type(rules) is list and 1 <= len(rules) <= len(allowed), 'Mapping rule budget')
    c.check(type(excluded) is list and len(excluded) <= len(rows), 'Exclusion budget')
    used, targets, omitted = set(), set(), set()
    resolved, blocked = [], []
    for r in rules:
        c.shaped(r, 'source', 'unit', 'target', 'gain', 'missing')
        c.ident(r['source'], r'[a-z][a-z0-9-]{0,23}')
        c.check(r['source'] in rows, 'Unknown source')
        row = rows[r['source']]
        c.check(r['unit'] == row['unit'], 'Unit mismatch')
        c.check(type(r['target']) is str and r['target'] in allowed and r['target'] not in targets, 'Unknown or duplicate target')
        c.check(type(r['gain']) is int and 1 <= r['gain'] <= 100, 'Positive integer gain required')
        c.check(r['missing'] == 'HOLD' or (renderer == 'signal-bars' and r['missing'] == 'PROPAGATE_NULL'), 'Missing policy incompatible with renderer')
        used.add(r['source']); targets.add(r['target'])
        v = row['value']; out = None if v is None else v*r['gain']
        c.check(out is None or out <= 10**9, 'Mapped value exceeds budget')
        if v is None and r['missing'] == 'HOLD': blocked.append(r['target'])
        resolved.append({'source':r['source'],'target':r['target'],'unit':row['unit'],'quality':row['quality'],'value':v,'mapped':out,'missing':r['missing']})
    for e in excluded:
        c.shaped(e,'source','reason'); c.ident(e['source'],r'[a-z][a-z0-9-]{0,23}')
        c.check(e['source'] in rows and e['source'] not in omitted and e['source'] not in used, 'Invalid exclusion')
        reason=e['reason']; c.check(type(reason) is str and 1<=len(reason)<=120 and not any(ord(ch)<32 or 0xd800<=ord(ch)<=0xdfff for ch in reason),'Invalid exclusion reason')
        omitted.add(e['source'])
    c.check(used | omitted == set(rows), 'Every metric must be mapped or explicitly excluded')
    c.check(len(c.canonical(p)) <= MAX_PRESET_BYTES,'Mapping byte budget')
    if renderer=='studio37':
        c.check(anchor is not None, 'Explicit Studio37 anchor required')
        a=deepcopy(anchor); d.check_anchor(a)
    else:
        c.check(anchor is None,'Signal Bars cannot inherit artistic state'); a={'kind':'none'}
    report={'schema':PLAN,'status':'HOLD' if blocked else 'READY','renderer':renderer,
            'dataset_sha256':c.sha(c.canonical(view)), 'preset_sha256':c.sha(c.canonical(p)),
            'anchor_sha256':d.digest(d.canonical(a)), 'source':source, 'mapping_id':p['id'], 'mapping_revision':p['revision'],
            'resolved':resolved, 'excluded':deepcopy(excluded),'untargeted':sorted(set(allowed)-targets),
            'hold_targets':blocked,'session_sha256':None,'publication_authorized':False}
    if blocked: return report,None
    s={'schema':mapping.SCHEMA,'dataset':{'source':'synthetic-demo','metrics':[{'id':r['id'],'label':r['label'],'unit':r['unit'],'value':r['value'],'quality':'missing' if r['value'] is None else 'synthetic'} for r in view['metrics']]},'preset':{'renderer':renderer,'rules':[{'source':r['source'],'target':r['target'],'gain':r['gain'],'curve':'linear'} for r in rules]},'timeline':{'tick':0,'rates':{k:0 for k in rows}}}
    session=d.build(s,None if renderer=='signal-bars' else a)
    report['session_sha256']=d.digest(session)
    return report,session


def verify_plan(report, *, trusted_plan_sha256, dataset, preset, anchor=None):
    """Rebuild, compare complete canonical report; digest supplied independently.
    This is planning integrity, not a commit receipt or renderer attestation.
    """
    c.ident(trusted_plan_sha256)
    c.check(c.sha(c.canonical(report))==trusted_plan_sha256,'Plan digest mismatch')
    expected,session=compile_plan(dataset,preset,anchor=anchor)
    c.check(c.canonical(expected)==c.canonical(report),'Plan reproduction mismatch')
    return session
