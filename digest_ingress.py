"""E1 source-neutral projection and revision-bound, in-memory intake. No LIVE writer."""
from collections import Counter
from threading import RLock
from copy import deepcopy
import re
import chronicle_adapter as c

DATASET = 'digest-source-dataset/0.1'
KINDS = ('repository','branch','commit','pr','release','run')
# Explicit B4 synthetic fixture receipts, not permission for real data.
B4 = frozenset((
    'bbf5be0d51b52e40eb5c73f436b9d57d34bdd814e8cc99b957f0b41bae2bdb25',
    '5bc51e9a969d4384bf11db330a6cde412f431e7a4cf8c8ca6005cdbb5b776a8a',
    '70d019a6c442bbc20c9c374462a836eb574a5b1a3662b00ddab52d819e4d3a21',
    'a69a46fdfbb47a4b3c39d6dc9e3a911d040b8f9313c3b045335a66cf037775d6',
    '3874b598a12a1ec5d9257a2cc37309f2af725c55a273efd16aa9dcdef542187c',
))


def metric(key, label, unit, value, quality):
    return dict(id=key,label=label,unit=unit,value=value,quality=quality)


def validate_dataset(doc):
    c.shaped(doc,'schema','source','metrics')
    c.check(doc['schema']==DATASET,'Dataset schema')
    source=doc['source']; c.shaped(source,'type','instance','receipt','selection','limitations')
    c.ident(source['instance'],r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}')
    c.check(source['type'] in ('manual-synthetic','chronicle-snapshot'),'Source type')
    if source['type']=='chronicle-snapshot':
        c.ident(source['receipt']); c.check(source['selection'] in ('all-exported',*KINDS),'Selection')
    else:
        c.check(source['receipt'] is None and source['selection'] is None,'Manual source cannot claim receipt')
    c.check(type(source['limitations']) is list and all(type(x) is str and 0<len(x)<=100 for x in source['limitations']), 'Limitations')
    rows=doc['metrics']; c.check(type(rows) is list and 1<=len(rows)<=64,'Metric budget')
    ids=set()
    for r in rows:
        c.shaped(r,'id','label','unit','value','quality')
        c.ident(r['id'],r'[a-z][a-z0-9-]{0,23}'); c.check(r['id'] not in ids,'Duplicate metric');ids.add(r['id'])
        for k,lim in [('label',60),('unit',24)]:
            c.check(type(r[k]) is str and 1<=len(r[k])<=lim and not any(ord(ch)<32 or 0xd800<=ord(ch)<=0xdfff for ch in r[k]),'Invalid text')
        v,q=r['value'],r['quality']
        allowed=('MANUAL_MISSING','MANUAL_SYNTHETIC') if source['type']=='manual-synthetic' else ('MISSING_SCOPE','UNKNOWN_REAL_COUNT','OBSERVED_EXPORT_COUNT')
        c.check(q in allowed,'Quality/source mismatch')
        if v is None:
            c.check(q in ('MISSING_SCOPE','UNKNOWN_REAL_COUNT','MANUAL_MISSING'),'Missing quality')
        else:
            c.check(type(v) is int and 0<=v<=10**9,'Metric value')
            c.check(q in ('OBSERVED_EXPORT_COUNT','MANUAL_SYNTHETIC'),'Value quality')
    return deepcopy(doc)


def manual(rows, *, instance):
    return validate_dataset({'schema':DATASET,'source':{'type':'manual-synthetic','instance':instance,'receipt':None,'selection':None,'limitations':['SYNTHETIC_NOT_LIVE']},'metrics':rows})


def project(snapshot, *, kind=None):
    """Counts of exported rows only, not inferred occurrence or current population."""
    c.check(kind is None or kind in KINDS,'Unknown kind')
    snapshot=c.load(snapshot.body,snapshot.manifest,trusted_digest=snapshot.trusted_digest,source_instance=snapshot.source_instance)
    doc,rows=snapshot.documents()
    coverage=[s for s in doc['coverage'] if kind is None or s['kind']==kind]
    scopes={s['scope'] for s in coverage}
    selected=[r for r in rows if r['scope'] in scopes]
    actions=Counter(r['action'] for r in selected if r['type']=='observation')
    obs=sum(actions.values()); corrections=sum(r['type']=='correction' for r in selected)
    q='OBSERVED_EXPORT_COUNT' if coverage else 'MISSING_SCOPE'
    values=[metric('observations','Exported observations','records',obs if coverage else None,q),
            metric('corrections','Exported corrections','records',corrections if coverage else None,q),
            metric('removed','Explicit REMOVED rows','records',actions['REMOVED'] if coverage else None,q),
            metric('real-events','Real source occurrences','events',None,'UNKNOWN_REAL_COUNT')]
    dataset=validate_dataset({'schema':DATASET,'source':{'type':'chronicle-snapshot','instance':snapshot.source_instance,'receipt':snapshot.trusted_digest,'selection':kind or 'all-exported','limitations':doc['limitations']},'metrics':values})
    return {'dataset':dataset,'coverage':coverage,'action_counts':dict(sorted(actions.items())) if coverage else None,'selected_records':len(selected) if coverage else None,'publication_authorized':False}


def synthetic_preview(snapshot):
    """Explicit B4-only proof of concept; real Chronicle inputs cannot enter D1."""
    c.check(snapshot.trusted_digest in B4,'Only sealed B4 synthetic fixtures may render')
    return _preview(project(snapshot)['dataset'])


def manual_preview(rows, *, instance):
    return _preview(manual(rows,instance=instance))


def _probe_session(dataset):
    # Pure lab mapping; only the guarded callers may supply a dataset.
    import digest_session as d
    rows=dataset['metrics']; c.check(1<=len(rows)<=4,'Probe has four slots')
    session={'schema':'aglab-mapping-session/0.1','dataset':{'source':'synthetic-demo','metrics':[{'id':r['id'],'label':r['label'],'unit':r['unit'],'value':r['value'],'quality':'missing' if r['value'] is None else 'synthetic'} for r in rows]},'preset':{'renderer':'signal-bars','rules':[{'source':r['id'],'target':f'bar:{i}','gain':1,'curve':'linear'} for i,r in enumerate(rows,1)]},'timeline':{'tick':0,'rates':{r['id']:0 for r in rows}}}
    return d.build(session)


def _preview(dataset):
    import digest_session as d
    data=_probe_session(dataset)
    result=d.preview(data,expected_sha256=d.digest(data))
    return {'svg':result['svg'],'state':result['state'],'session':data,'receipt':{'schema':'digest-e1-probe/0.1','dataset_sha256':c.sha(c.canonical(dataset)),'source':deepcopy(dataset['source']),'renderer_receipt':result['receipt'],'publication_authorized':False}}


class Intake:
    """One caller-bound snapshot namespace; CAS replacement, not event append."""
    def __init__(self):
        self._lock=RLock();self._snapshot=None;self._revision=0

    def current(self):
        with self._lock:
            return self._revision,self._snapshot

    def replace(self,body,manifest,*,trusted_digest,source_instance,expected_revision):
        incoming=c.load(body,manifest,trusted_digest=trusted_digest,source_instance=source_instance)
        with self._lock:
            c.check(type(expected_revision) is int and expected_revision==self._revision,'Stale intake revision')
            if self._snapshot is not None:
                previous=self._snapshot
                old,old_rows=previous.documents(); new,new_rows=incoming.documents()
                c.check((previous.source_instance,old['mode'],old['lineage'])==(source_instance,new['mode'],new['lineage']),'Different namespace; open a separate view')
                if previous.trusted_digest==incoming.trusted_digest:
                    return self._revision
                by_scope={e['scope']:e for e in old['coverage']}
                # Build indexes once; no implicit union of source views.
                old_index={};new_index={}
                for r in old_rows:old_index.setdefault(r['scope'],[]).append(r)
                for r in new_rows:new_index.setdefault(r['scope'],[]).append(r)
                for e in new['coverage']:
                    before=by_scope.get(e['scope'])
                    if before is None:continue
                    c.check(e['kind']==before['kind'] and e['revision']>=before['revision'] and e['windows'][:before['revision']]==before['windows'],'Coverage conflict or regression')
                    if e['revision']==before['revision']:
                        c.check(old_index.get(e['scope'],[])==new_index.get(e['scope'],[]),'Same-revision change requires explicit review')
                    else:
                        prior={r['id']:r for r in old_index.get(e['scope'],[]) if r['type']=='observation'}
                        later={r['id']:r for r in new_index.get(e['scope'],[]) if r['type']=='observation'}
                        c.check(all(later.get(k)==v for k,v in prior.items()),'Historical observation conflict')
            self._snapshot=incoming;self._revision+=1
            return self._revision
