"""E1-C1 experimental binding. Synthetic Signal Bars only; trusted local caller.
No external source data or ledger is written independently of the D3 commit.
"""
import chronicle_adapter as c
import digest_ingress as i
import digest_provenance as p
import digest_watermark as w

SCHEMA='digest-e1-binding/0.1-experimental'


def _marks(doc, source):
    marks=w.validate_checkpoint(doc)
    c.check((doc['source_instance'],doc['current_manifest_sha256'])==(source['instance'],source['receipt']),'Watermark source mismatch')
    return marks


def prepare(previous, *, source_instance, body=None, manifest=None, trusted_digest=None,
            previous_source=None, manual_rows=None):
    """Prepare from last confirmed metadata only; require previous source bytes for advance.
    Caller supplies previous_source=(body,manifest), verified against the committed digest.
    No source bytes are persisted. Stage produces no rendering or confirmed advancement.
    """
    prior=None if previous is None else previous['dataset']['source']
    if manual_rows is not None:
        c.check(body is None and manifest is None and trusted_digest is None and previous_source is None,'Ambiguous manual input')
        dataset=i.manual(manual_rows,instance=source_instance)
        c.check(prior is None or prior==dataset['source'],'Source change requires separate work')
        watermark=None
    else:
        c.check(trusted_digest in i.B4,'Only sealed B4 synthetic receipts may enter E1-C1')
        if previous is None:
            c.check(previous_source is None,'No preceding source for genesis')
            intake=w.Intake()
        else:
            c.check(prior['type']=='chronicle-snapshot' and prior['instance']==source_instance,'Source change requires separate work')
            c.check(type(previous_source) is tuple and len(previous_source)==2,'Previous exact source required')
            raw=c.canonical(previous['watermark'])
            intake=w.Intake.restore(raw,trusted_checkpoint_sha256=c.sha(raw),body=previous_source[0],manifest=previous_source[1],trusted_manifest_sha256=prior['receipt'],source_instance=source_instance)
            c.check(i.project(intake.current()[1])['dataset']==previous['dataset'],'Previous projection mismatch')
        intake.replace(body,manifest,trusted_digest=trusted_digest,source_instance=source_instance,expected_revision=intake.current()[0])
        dataset=i.project(intake.current()[1])['dataset'];watermark=c.decode(intake.export())
    return i._probe_session(dataset),c.canonical({'dataset':dataset,'watermark':watermark})


def _evidence(dataset,session,svg,d1_receipt):
    receipt={'schema':'digest-e1-probe/0.1','dataset_sha256':c.sha(c.canonical(dataset)),
             'source':dataset['source'],'renderer_receipt':d1_receipt,'publication_authorized':False}
    return p._seal(dataset,{'session':session,'svg':svg,'receipt':receipt})


def bind(metadata,session,svg,d1_receipt):
    doc=c.decode(metadata); c.shaped(doc,'dataset','watermark')
    raw=_evidence(doc['dataset'],session,svg,d1_receipt)
    binding={'schema':SCHEMA,**doc,'evidence_sha256':c.sha(raw),'publication_authorized':False}
    validate(binding,session,svg,d1_receipt)
    return binding


def validate(binding,session,svg,d1_receipt):
    c.shaped(binding,'schema','dataset','watermark','evidence_sha256','publication_authorized')
    c.check(binding['schema']==SCHEMA and binding['publication_authorized'] is False,'E1 binding schema')
    dataset=i.validate_dataset(binding['dataset']); source=dataset['source']
    raw=_evidence(dataset,session,svg,d1_receipt)
    # The envelope is reconstructed without storing duplicate session or SVG bytes.
    p.load(raw,trusted_sha256=binding['evidence_sha256'])
    if source['type']=='manual-synthetic':
        c.check(binding['watermark'] is None and dataset==i.manual(dataset['metrics'],instance=source['instance']),'Invalid manual metadata')
    else:
        c.check(source['selection']=='all-exported','Only full selected view in this probe')
        _marks(binding['watermark'],source)
    return raw


def follows(a,b):
    """Archive-local invariant checks; raw prefix proof is performed in prepare()."""
    x,y=a['dataset']['source'],b['dataset']['source']
    c.check((x['type'],x['instance'])==(y['type'],y['instance']),'Source namespace changed')
    if x['type']=='manual-synthetic': return
    old,new=a['watermark'],b['watermark']
    c.check((old['mode'],old['lineage'])==(new['mode'],new['lineage']),'Watermark namespace changed')
    if x['receipt']==y['receipt']:
        c.check(old==new and a['dataset']==b['dataset'],'Same source changed');return
    c.check(new['revision']==old['revision']+1,'Watermark revision discontinuity')
    before,after=_marks(old,x),_marks(new,y)
    for k,v in before.items():
        c.check(k in after,'Watermark eviction')
        z=after[k]
        c.check(z['kind']==v['kind'] and z['revision']>=v['revision'],'Watermark regression')
        if z['revision']==v['revision']:c.check(z==v,'Same-revision watermark changed')
        else:
            c.check(z['observation_count']>=v['observation_count'] and z['correction_count']>=v['correction_count'],'Watermark count regression')


def validate_floor(floor):
    c.shaped(floor,'dataset','watermark')
    dataset=i.validate_dataset(floor['dataset']); source=dataset['source']
    if source['type']=='manual-synthetic':
        c.check(floor['watermark'] is None and dataset==i.manual(dataset['metrics'],instance=source['instance']),'Invalid manual floor')
    else:
        c.check(source['receipt'] in i.B4 and source['selection']=='all-exported','Unqualified floor source')
        _marks(floor['watermark'],source)
    return floor


def metadata(binding):
    return validate_floor({k:binding[k] for k in ('dataset','watermark')})


def observed_follows(a,b,gap):
    """Necessary conditions across observed windows, not proof of missing history."""
    validate_floor(metadata(a));validate_floor(metadata(b))
    x,y=a['dataset']['source'],b['dataset']['source']
    c.check((x['type'],x['instance'])==(y['type'],y['instance']),'Source namespace changed')
    c.check(type(gap) is int and gap>=0,'Invalid observed gap')
    if gap==0:c.check(metadata(a)==metadata(b),'Same artistic revision metadata changed');return
    if x['type']=='manual-synthetic':return
    old,new=a['watermark'],b['watermark']
    c.check((old['mode'],old['lineage'])==(new['mode'],new['lineage']),'Watermark namespace changed')
    delta=new['revision']-old['revision']
    c.check(0<=delta<=gap,'Observed intake revision contradiction')
    if delta==0:
        c.check(old==new and a['dataset']==b['dataset'],'Same intake revision changed');return
    if gap==1:
        follows(a,b);return
    before,after=_marks(old,x),_marks(new,y)
    for k,v in before.items():
        c.check(k in after,'Observed scope eviction');z=after[k]
        c.check(z['kind']==v['kind'] and z['revision']>=v['revision'],'Observed scope regression')
        if z['revision']==v['revision']:c.check(z==v,'Observed same-revision conflict')
        else:c.check(z['observation_count']>=v['observation_count'] and z['correction_count']>=v['correction_count'],'Observed count regression')
