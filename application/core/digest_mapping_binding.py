"""E2b fixed author mapping: manual synthetic, explicit Genesis only.
Preset pin is immutable origin metadata. No renderer, source IO or editing.
"""
from copy import deepcopy
import chronicle_adapter as c
import digest_ingress as i
import digest_session as d
import digest_stateful_binding as sb
from e2b_mapping import compile_plan, MAX_PRESET_BYTES, SCHEMA as PRESET_SCHEMA

SCHEMA='digest-e1-binding/0.4-fixed-mapping-experimental'
FORK_SCHEMA='digest-e1-binding/0.5-fixed-mapping-fork-experimental'
SCHEMAS=(SCHEMA,FORK_SCHEMA)
EVIDENCE='digest-fixed-mapping-evidence/0.1-experimental'


def pin(preset, source_instance):
    p=deepcopy(preset)
    c.shaped(p,'schema','id','revision','renderer','rules','excluded')
    c.check(p['schema']==PRESET_SCHEMA and p['renderer'] in ('signal-bars','studio37'),'Mapping preset')
    raw=c.canonical(p); c.check(len(raw)<=MAX_PRESET_BYTES,'Mapping byte budget')
    out={'preset_sha256':c.sha(raw),'renderer':p['renderer'],'source_instance':source_instance}
    validate_pin(out)
    return out


def validate_pin(p):
    c.shaped(p,'preset_sha256','renderer','source_instance');c.ident(p['preset_sha256'])
    c.check(p['renderer'] in ('signal-bars','studio37'),'Mapping renderer')
    i.manual([i.metric('pin','Pin','units',0,'MANUAL_SYNTHETIC')],instance=p['source_instance'])


def check_pin(binding, expected):
    validate_pin(expected)
    c.check(binding.get('schema') in SCHEMAS and pin(binding['preset'],binding['dataset']['source']['instance'])==expected,'Fixed mapping origin mismatch')


def _interpret(report, anchor, base):
    if base==0:return 'INITIAL'
    if report['renderer']=='signal-bars':return 'EXPLICIT_UPDATE'
    old=anchor['input'];by_pid={r['pid']:r for r in old['nuclei']}
    pairs=[]
    for r in report['resolved']:
        t=r['target'].split(':');before=old['counts'][t[1]] if t[0]=='count' else by_pid[int(t[1])][t[2]]
        pairs.append((before,r['mapped']))
    c.check(any(a!=b for a,b in pairs),'Unchanged mapped Studio37 input: HOLD')
    return 'EXPLICIT_CORRECTION' if any(b<a for a,b in pairs) else 'OBSERVED'


def prepare(current, *, dataset, preset, expected_pin, interpret_correction=False):
    c.check(type(interpret_correction) is bool,'Explicit boolean interpretation required')
    view=i.validate_dataset(dataset);p=deepcopy(preset)
    c.check(pin(p,view['source']['instance'])==expected_pin,'Fixed preset/source cannot change')
    if current is None:base=0;anchor=sb.template()['anchor'] if p['renderer']=='studio37' else None
    else:
        prior=current['receipt']['e1_binding'];check_pin(prior,expected_pin)
        c.check(prior['dataset']['source']==view['source'],'Source change forbidden')
        base=current['revision'];anchor=d.make_anchor(current['input'],current['state']) if p['renderer']=='studio37' else None
    report,session=compile_plan(view,p,anchor=anchor)
    c.check(session is not None and report['status']=='READY','Missing mapping: HOLD')
    mode=_interpret(report,anchor,base)
    c.check(interpret_correction==(mode=='EXPLICIT_CORRECTION'),'Explicit correction required; no spurious correction')
    return session,c.canonical({'schema':SCHEMA,'dataset':view,'preset':p,'plan':report,'watermark':None,'interpretation':mode})


def _evidence(meta,session,svg,receipt,state,base_revision):
    c.shaped(meta,'schema','dataset','preset','plan','watermark','interpretation')
    c.check(meta['schema']==SCHEMA and meta['watermark'] is None,'Mapping binding schema')
    c.check(type(base_revision) is int and base_revision>=0,'Base revision')
    doc=d.load(session,expected_sha256=d.digest(session));renderer=doc['engine']['renderer']
    anchor=doc['anchor'] if renderer=='studio37' else None
    if renderer=='studio37' and base_revision==0:c.check(anchor==sb.template()['anchor'],'Pinned Genesis anchor required')
    report,expected_session=compile_plan(meta['dataset'],meta['preset'],anchor=anchor)
    c.check(expected_session==session and c.canonical(report)==c.canonical(meta['plan']),'Mapping plan/session mismatch')
    c.check(meta['interpretation']==_interpret(report,anchor,base_revision),'Mapping interpretation mismatch')
    c.check(type(svg) is bytes and 0<len(svg)<=6_000_000,'SVG budget')
    expected={'schema':'digest-lab-preview/0.1','session_sha256':d.digest(session),'mapping_session_sha256':d.digest(d.canonical(doc['mapping_session'])),'svg_sha256':d.digest(svg),'state_sha256':None if state is None else d.digest(d.canonical(state)),'renderer':renderer,'publication_authorized':False}
    if renderer=='studio37':
        plan=d.plan(session,expected_sha256=d.digest(session));d.check_state(plan['input'],state)
        _,_,evidence,phases,_=d.contract.validate(plan['input'])
        for k,row in state['projects'].items():
            old=plan['previous']['projects'][k]
            c.check(row['evidence_peak']==max(old['evidence_peak'],evidence[k]['observed']) and row['cycle_peak']==max(old['cycle_peak'],evidence[k]['cycles']) and row['maturity']==max(old['maturity'],d.PHASE_MATURITY[phases[k]]),'State transition mismatch')
        expected.update({k:plan['receipt'][k] for k in ('anchor_sha256','input_sha256','previous_state_sha256')})
    else:c.check(state is None,'Stateless memory')
    c.check(d.canonical(receipt)==d.canonical(expected),'Mapping artifact receipt mismatch')
    return c.canonical({'schema':EVIDENCE,'metadata':meta,'base_live_revision':base_revision,'renderer_receipt':expected,'publication_authorized':False})


def bind(metadata,session,svg,receipt,*,state,base_revision):
    meta=c.decode(metadata);raw=_evidence(meta,session,svg,receipt,state,base_revision)
    return {**meta,'evidence_sha256':c.sha(raw),'publication_authorized':False}


def validate(binding,session,svg,receipt,*,state,base_revision):
    if binding.get('schema')==FORK_SCHEMA:
        return validate_fork(binding,session,svg,receipt,state=state,base_revision=base_revision)
    c.shaped(binding,'schema','dataset','preset','plan','watermark','interpretation','evidence_sha256','publication_authorized')
    c.check(binding['publication_authorized'] is False,'Publication forbidden')
    meta={k:v for k,v in binding.items() if k not in ('evidence_sha256','publication_authorized')}
    raw=_evidence(meta,session,svg,receipt,state,base_revision)
    c.check(c.sha(raw)==binding['evidence_sha256'],'Mapping evidence integrity')
    return raw


def follows(a,b):
    c.check(a.get('schema') in SCHEMAS and b.get('schema')==SCHEMA,'Mapping mode change forbidden')
    c.check(c.canonical(a['preset'])==c.canonical(b['preset']) and a['dataset']['source']==b['dataset']['source'],'Fixed mapping continuity')


def historical_binding(binding):
    return {**{k:binding[k] for k in ('dataset','preset','plan','watermark','interpretation','publication_authorized')},
            'schema':SCHEMA,'evidence_sha256':binding['historical_evidence_sha256']}


def fork_binding(snapshot):
    old=snapshot['receipt']['e1_binding'];c.check(old['schema']==SCHEMA,'Root mapping source required')
    meta={**old,'schema':FORK_SCHEMA,'source_revision':snapshot['revision'],'historical_evidence_sha256':old['evidence_sha256']}
    meta.pop('evidence_sha256')
    return {**meta,'evidence_sha256':c.sha(c.canonical(meta))}


def validate_fork(binding,session,svg,receipt,*,state,base_revision):
    c.shaped(binding,'schema','dataset','preset','plan','watermark','interpretation','evidence_sha256','publication_authorized','source_revision','historical_evidence_sha256')
    n=binding['source_revision'];c.check(base_revision==0 and type(n) is int and n>0 and binding['publication_authorized'] is False,'Historical fork is first revision only')
    validate(historical_binding(binding),session,svg,receipt,state=state,base_revision=n-1)
    raw=c.canonical({k:v for k,v in binding.items() if k!='evidence_sha256'})
    c.check(c.sha(raw)==binding['evidence_sha256'],'Mapping fork digest');return raw


def observed_follows(old,new,gap):
    c.check(type(gap) is int and gap>0,'Observed gap')
    follows(old['receipt']['e1_binding'],new['receipt']['e1_binding'])
    if old['state'] is not None:sb.observed_follows(old,new,gap)
