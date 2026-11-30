"""E1b bounded continuity ledger. Explicit export/restore, no filesystem writes."""
from copy import deepcopy
from threading import RLock
import chronicle_adapter as c

SCHEMA='digest-intake-watermark/0.1'
MAX_SCOPES=1000
MAX_BYTES=1024*1024

def _hash(rows):
    return c.sha(c.canonical(rows))

def _group(snapshot):
    m,rows=snapshot.documents(); groups={e['scope']:[] for e in m['coverage']}
    for r in rows: groups[r['scope']].append(r)
    return m,groups

def _corrections(rows):
    # Local correction IDs are snapshot-local; compare semantic rows, not ordinals.
    return [{k:r[k] for k in ('target','recorded_at')} for r in rows if r['type']=='correction']

def _record(e,rows):
    corr=_corrections(rows)
    obs=[r for r in rows if r['type']=='observation']
    return dict(scope=e['scope'],kind=e['kind'],revision=e['revision'],cutoff=e['cutoff'],windows_sha256=_hash(e['windows']),observation_count=len(obs),observations_sha256=_hash(obs),records_sha256=_hash(rows),correction_count=len(corr),corrections_sha256=_hash(corr))

def _advance(old,e,rows):
    new=_record(e,rows)
    if old is not None:
        c.check(new['kind']==old['kind'] and new['revision']>=old['revision'],'Scope revision regression or kind conflict')
        c.check(_hash(e['windows'][:old['revision']])==old['windows_sha256'],'Coverage history conflict')
        if new['revision']==old['revision']:
            c.check(new==old,'Same-revision conflict; explicit review required')
        else:
            obs=[r for r in rows if r['type']=='observation']
            c.check(len(obs)>=old['observation_count'] and _hash(obs[:old['observation_count']])==old['observations_sha256'],'Observation prefix conflict; explicit review required')
            corr=_corrections(rows)
            c.check(len(corr)>=old['correction_count'] and _hash(corr[:old['correction_count']])==old['corrections_sha256'],'Correction history conflict; explicit review required')
    return new

def validate_checkpoint(doc):
    """Validate checkpoint structure without asserting source truth or prefix proof."""
    c.check(len(c.canonical(doc))<=MAX_BYTES,'Watermark byte budget')
    c.shaped(doc,'schema','revision','source_instance','mode','lineage','current_manifest_sha256','scopes','publication_authorized')
    c.check(doc['schema']==SCHEMA and doc['publication_authorized'] is False,'Checkpoint schema or publication flag')
    c.check(type(doc['revision']) is int and doc['revision']>=1,'Invalid intake revision')
    c.ident(doc['source_instance'],r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}')
    c.ident(doc['current_manifest_sha256'])
    c.check(doc['mode'] in ('local','pseudonymous'),'Watermark mode')
    if doc['mode']=='local': c.check(doc['lineage'] is None,'Local lineage')
    else: c.ident(doc['lineage'])
    c.check(type(doc['scopes']) is list and 1<=len(doc['scopes'])<=MAX_SCOPES,'Scope budget')
    marks={}
    for r in doc['scopes']:
        c.shaped(r,'scope','kind','revision','cutoff','windows_sha256','observation_count','observations_sha256','records_sha256','correction_count','corrections_sha256')
        c.check(r['kind'] in c.KINDS,'Scope kind');c.ident(r['scope'],c.HEX if doc['mode']=='pseudonymous' else r'repo:'+c.NUM+':'+r['kind'])
        c.check(r['scope'] not in marks,'Duplicate scope');c.time(r['cutoff'])
        c.check(type(r['revision']) is int and 1<=r['revision']<=c.ITEM_CAP and type(r['observation_count']) is int and 0<=r['observation_count']<=c.ITEM_CAP,'Scope limits')
        c.check(type(r['correction_count']) is int and 0<=r['correction_count']<=c.ITEM_CAP and r['observation_count']+r['correction_count']<=c.ITEM_CAP,'Correction limits')
        for key in ('windows_sha256','observations_sha256','records_sha256','corrections_sha256'):c.ident(r[key])
        marks[r['scope']]=r
    c.check(list(marks)==sorted(marks),'Noncanonical scope order')
    return marks

class Intake:
    def __init__(self):
        self._lock=RLock();self._snapshot=None;self._revision=0;self._marks={}

    def current(self):
        with self._lock:return self._revision,self._snapshot

    def replace(self,body,manifest,*,trusted_digest,source_instance,expected_revision):
        incoming=c.load(body,manifest,trusted_digest=trusted_digest,source_instance=source_instance)
        m,groups=_group(incoming)
        with self._lock:
            c.check(type(expected_revision) is int and expected_revision==self._revision,'Stale intake revision')
            if self._snapshot is not None:
                previous=self._snapshot; old,_=previous.documents()
                c.check((previous.source_instance,old['mode'],old['lineage'])==(source_instance,m['mode'],m['lineage']),'Different namespace; open separate view')
                if previous.trusted_digest==incoming.trusted_digest:return self._revision
            marks=dict(self._marks)
            for e in m['coverage']:
                scope=e['scope'];marks[scope]=_advance(marks.get(scope),e,groups[scope])
            c.check(len(marks)<=MAX_SCOPES,'Watermark scope budget; no implicit eviction')
            self._snapshot=incoming;self._marks=marks;self._revision+=1
            return self._revision

    def export(self):
        """Returns a canonical metadata checkpoint; caller stores trusted hash separately."""
        with self._lock:
            c.check(self._snapshot is not None,'Empty intake')
            s=self._snapshot;m,_=s.documents()
            doc=dict(schema=SCHEMA,revision=self._revision,source_instance=s.source_instance,mode=m['mode'],lineage=m['lineage'],current_manifest_sha256=s.trusted_digest,scopes=[deepcopy(self._marks[k]) for k in sorted(self._marks)],publication_authorized=False)
            raw=c.canonical(doc);c.check(len(raw)<=MAX_BYTES,'Watermark byte budget');return raw

    @classmethod
    def restore(cls,raw,*,trusted_checkpoint_sha256,body,manifest,trusted_manifest_sha256,source_instance):
        """Restore only against independently trusted checkpoint AND current source bytes."""
        try:
            c.ident(trusted_checkpoint_sha256)
            c.check(type(raw) is bytes and 0<len(raw)<=MAX_BYTES and c.sha(raw)==trusted_checkpoint_sha256,'Checkpoint integrity')
            doc=c.decode(raw);marks=validate_checkpoint(doc)
            s=c.load(body,manifest,trusted_digest=trusted_manifest_sha256,source_instance=source_instance);m,groups=_group(s)
            c.check((doc['source_instance'],doc['mode'],doc['lineage'],doc['current_manifest_sha256'])==(source_instance,m['mode'],m['lineage'],s.trusted_digest),'Checkpoint/source mismatch')
            for e in m['coverage']:c.check(marks.get(e['scope'])==_record(e,groups[e['scope']]),'Current scope watermark mismatch')
            v=cls();v._snapshot=s;v._revision=doc['revision'];v._marks=marks;return v
        except (TypeError,KeyError,UnicodeError,OverflowError,RecursionError,AttributeError) as e:raise ValueError('Malformed watermark') from e
