"""E1b portable evidence envelope. No LIVE mutation, storage or real-data render."""
import chronicle_adapter as c
import digest_ingress as ingress

SCHEMA='digest-probe-evidence/0.1'
MAX_BYTES=1024*1024

def _seal(dataset,out):
    doc=dict(schema=SCHEMA,dataset=dataset,session=out['session'].decode('utf-8'),svg=out['svg'].decode('utf-8'),receipt=out['receipt'],publication_authorized=False)
    raw=c.canonical(doc);c.check(len(raw)<=MAX_BYTES,'Evidence byte budget');return raw

def seal_chronicle(snapshot):
    # The existing public B4-only guard remains authoritative.
    return _seal(ingress.project(snapshot)['dataset'],ingress.synthetic_preview(snapshot))

def seal_manual(rows,*,instance):
    return _seal(ingress.manual(rows,instance=instance),ingress.manual_preview(rows,instance=instance))

def load(raw,*,trusted_sha256):
    """Integrity and internal binding only; does not prove original source or rerender."""
    import digest_session as d
    try:
        c.ident(trusted_sha256)
        c.check(type(raw) is bytes and 0<len(raw)<=MAX_BYTES and c.sha(raw)==trusted_sha256,'Evidence integrity')
        doc=c.decode(raw);c.shaped(doc,'schema','dataset','session','svg','receipt','publication_authorized')
        c.check(doc['schema']==SCHEMA and doc['publication_authorized'] is False,'Evidence schema or publication flag')
        dataset=ingress.validate_dataset(doc['dataset']);r=doc['receipt'];c.shaped(r,'schema','dataset_sha256','source','renderer_receipt','publication_authorized')
        c.check(r['schema']=='digest-e1-probe/0.1' and r['publication_authorized'] is False and r['dataset_sha256']==c.sha(c.canonical(dataset)) and r['source']==dataset['source'],'Dataset/receipt mismatch')
        source=dataset['source'];c.check(source['type']=='manual-synthetic' or source['receipt'] in ingress.B4,'Non-B4 renderer binding')
        rr=r['renderer_receipt'];c.shaped(rr,'schema','session_sha256','mapping_session_sha256','svg_sha256','renderer','state_sha256','publication_authorized')
        session=doc['session'].encode('utf-8');svg=doc['svg'].encode('utf-8');c.check(rr['schema']=='digest-lab-preview/0.1' and rr['renderer']=='signal-bars' and rr['publication_authorized'] is False and rr['state_sha256'] is None and rr['session_sha256']==c.sha(session) and rr['svg_sha256']==c.sha(svg),'Renderer receipt mismatch')
        s=d.load(session,expected_sha256=rr['session_sha256'])['mapping_session'];c.check(rr['mapping_session_sha256']==d.digest(d.canonical(s)),'Mapping digest mismatch')
        rows=dataset['metrics'];c.check(1<=len(rows)<=4,'Probe slot budget')
        expected=[dict(id=x['id'],label=x['label'],unit=x['unit'],value=x['value'],quality='missing' if x['value'] is None else 'synthetic') for x in rows]
        c.check(s['dataset']=={'source':'synthetic-demo','metrics':expected} and s['preset']=={'renderer':'signal-bars','rules':[dict(source=x['id'],target=f'bar:{i}',gain=1,curve='linear') for i,x in enumerate(rows,1)]} and s['timeline']=={'tick':0,'rates':{x['id']:0 for x in rows}},'Probe session/dataset mismatch')
        return doc
    except (TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError) as e:raise ValueError('Malformed evidence') from e

def verify_chronicle_source(raw,*,trusted_sha256,snapshot):
    """Verify actual independently trusted source and projection, without rerender."""
    doc=load(raw,trusted_sha256=trusted_sha256)
    c.check(snapshot.trusted_digest in ingress.B4,'Non-B4 source')
    c.check(doc['dataset']==ingress.project(snapshot)['dataset'],'Source/projection mismatch')
    return doc
