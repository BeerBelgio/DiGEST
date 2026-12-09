"""D3a storage spike: trusted local POSIX directory; no D2 hydration or UI.
Single bounded archive, current + previous. Caller must reconcile uncertain saves.
"""
import base64
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import stat
import tempfile
import digest_session as d
import digest_origin as g

MAX_SVG = 6_000_000
MAX_FILE = 24 * 1024 * 1024
SCHEMA = 'digest-local-store/0.1'
ORIGIN_SCHEMA = 'digest-local-store/0.2'
E1_SCHEMA = 'digest-local-store/0.3'  # experimental, not frozen

class Conflict(ValueError): pass
class UncertainCommit(OSError): pass


def require(ok, msg):
    if not ok: raise ValueError(msg)


def exact(obj, names):
    require(type(obj) is dict and set(obj)==set(names.split()), 'Unexpected fields')


def uid(v):
    require(type(v) is str and re.fullmatch('[0-9a-f]{32}', v) is not None, 'Invalid ID')
    return v


def rev(v):
    require(type(v) is int and v >= 0, 'Invalid revision')
    return v


def encode(b): return base64.b64encode(b).decode('ascii')
def decode(s, limit):
    require(type(s) is str and len(s) <= 4*((limit+2)//3), 'Encoded bytes exceed limit')
    b=base64.b64decode(s, validate=True)
    require(0 < len(b) <= limit and encode(b)==s, 'Invalid canonical bytes')
    return b


def seal(snapshot):
    """Convert exact D2 confirmed snapshot to a verified transport record."""
    exact(snapshot, 'preview_id svg state input receipt receipt_sha256 session revision commit_id parent_commit_id commit_receipt commit_receipt_sha256')
    r={**snapshot, 'svg':encode(snapshot['svg']), 'session':encode(snapshot['session'])}
    validate(r)
    return {'record':r,'sha256':d.digest(d.canonical(r))}


def validate(r):
    exact(r,'preview_id svg state input receipt receipt_sha256 session revision commit_id parent_commit_id commit_receipt commit_receipt_sha256')
    svg=decode(r['svg'],MAX_SVG); session=decode(r['session'],d.MAX_BYTES)
    p,c=r['receipt'],r['commit_receipt']
    exact(p,'schema work_id preview_id base_live_revision draft_revision d1_receipt publication_authorized' + (' origin_binding' if 'origin_binding' in p else '') + (' e1_binding' if 'e1_binding' in p else ''))
    exact(c,'schema work_id commit_id parent_commit_id revision base_live_revision draft_revision approval_id preview_id preview_receipt_sha256 session_sha256 svg_sha256 state_sha256 publication_authorized')
    require(p['schema']==('digest-local-preview/0.3' if 'e1_binding' in p else 'digest-local-preview/0.2' if 'origin_binding' in p else 'digest-local-preview/0.1') and c['schema']=='digest-local-commit/0.1','Receipt schema')
    require('e1_binding' not in p or 'origin_binding' in p,'E1 requires Genesis binding')
    require(p['publication_authorized'] is False and c['publication_authorized'] is False,'Publication forbidden')
    require(uid(p['work_id'])==uid(c['work_id']) and uid(p['preview_id'])==uid(c['preview_id'])==uid(r['preview_id']), 'Identity mismatch')
    uid(c['approval_id']); require(uid(c['commit_id'])==uid(r['commit_id']), 'Commit identity')
    n=rev(r['revision']); require(n>0 and rev(c['revision'])==n and rev(c['base_live_revision'])==rev(p['base_live_revision'])==n-1,'Revision mismatch')
    require(rev(c['draft_revision'])==rev(p['draft_revision']) and c['draft_revision']>=n,'Draft revision mismatch')
    if 'origin_binding' in p: g.validate_binding(p['origin_binding'],n)
    require(c['parent_commit_id']==r['parent_commit_id'], 'Parent mismatch')
    if n==1: require(r['parent_commit_id'] is None,'Genesis parent')
    else: require(uid(r['parent_commit_id'])!=r['commit_id'],'Self parent')
    require(d.digest(d.canonical(p))==r['receipt_sha256']==c['preview_receipt_sha256'],'Preview digest mismatch')
    require(d.digest(d.canonical(c))==r['commit_receipt_sha256'],'Commit digest mismatch')
    sh=d.digest(session); gh=d.digest(svg)
    st=None if r['state'] is None else d.canonical(r['state'])
    require(st is None or len(st)<=d.MAX_BYTES,'State budget')
    st_hash=None if st is None else d.digest(st)
    require((c['session_sha256'],c['svg_sha256'],c['state_sha256'])==(sh,gh,st_hash),'Artifact digest mismatch')
    doc=d.load(session,expected_sha256=sh); renderer=doc['engine']['renderer']
    expected={'schema':'digest-lab-preview/0.1','session_sha256':sh,'mapping_session_sha256':d.digest(d.canonical(doc['mapping_session'])),'svg_sha256':gh,'state_sha256':st_hash,'renderer':renderer,'publication_authorized':False}
    if renderer=='centric-evolution-b':
        import centric_session as ext
        plan=d.plan(session,expected_sha256=sh)
        require(d.canonical(r['input'])==d.canonical(plan['input']),'Centric input mismatch')
        ext.check_result(doc,r['state'])
        require('origin_binding' in p and r['state']['revision']>=n,'Centric local/artistic revision mismatch')
        expected.update({k:plan['receipt'][k] for k in ('anchor_sha256','input_sha256','previous_state_sha256')})
        require('e1_binding' not in p,'Centric E2b not qualified')
    elif renderer=='studio37':
        plan=d.plan(session,expected_sha256=sh)
        require(d.canonical(r['input'])==d.canonical(plan['input']),'Input mismatch')
        d.check_state(plan['input'],r['state'])
        expected.update({k:plan['receipt'][k] for k in ('anchor_sha256','input_sha256','previous_state_sha256')})
    else: require(r['state'] is None and r['input'] is None,'Stateless memory')
    require(d.canonical(p['d1_receipt'])==d.canonical(expected),'D1 receipt mismatch')
    if 'e1_binding' in p:
        import digest_e1_binding as e
        import digest_mapping_binding as m
        if p['e1_binding'].get('schema') in m.SCHEMAS:
            m.validate(p['e1_binding'],session,svg,expected,state=r['state'],base_revision=n-1)
        elif renderer == 'studio37':
            import digest_stateful_binding as sb
            sb.validate(p['e1_binding'],session,svg,expected,state=r['state'],base_revision=n-1)
        else:
            e.validate(p['e1_binding'],session,svg,expected)
    return doc


def unseal(s):
    exact(s,'record sha256'); r=s['record']
    require(d.digest(d.canonical(r))==s['sha256'],'Record digest mismatch')
    validate(r)
    return {**r,'svg':decode(r['svg'],MAX_SVG),'session':decode(r['session'],d.MAX_BYTES)}


def follows(a,b,origin=None):
    """b is the immediate successor of a (validated decoded snapshots)."""
    require(b['revision']==a['revision']+1 and b['parent_commit_id']==a['commit_id'],'Broken lineage')
    require(b['receipt']['work_id']==a['receipt']['work_id'],'Different work')
    require(b['receipt']['draft_revision']>a['receipt']['draft_revision'],'Draft revision regression')
    old=d.load(a['session'],expected_sha256=d.digest(a['session']))
    new=d.load(b['session'],expected_sha256=d.digest(b['session']))
    require(old['engine']==new['engine'],'Renderer change')
    x,y=a['receipt'].get('e1_binding'),b['receipt'].get('e1_binding')
    require((x is None)==(y is None),'E1 mode change forbidden')
    if x is not None:
        import digest_e1_binding as e
        floor=None if origin is None else origin['intent'].get('e1_fork')
        import digest_mapping_binding as m
        if x.get('schema') in m.SCHEMAS or y.get('schema') in m.SCHEMAS:m.follows(x,y)
        else:e.follows(floor['floor'] if floor is not None and a['revision']==1 else x,y)
    if old['engine']['renderer'] in ('studio37','centric-evolution-b'):
        require(d.canonical(new['anchor'])==d.canonical(d.make_anchor(a['input'],a['state'])),'Broken memory continuity')


def archive(current, previous, *, origin=None):
    body={'schema':SCHEMA,'current':current,'previous':previous}
    if origin is not None: body.update(schema=ORIGIN_SCHEMA,origin=origin)
    if 'e1_binding' in current['record']['receipt']:
        require(origin is not None,'E1 origin required')
        body['schema']=E1_SCHEMA
    raw=d.canonical({'body':body,'sha256':d.digest(d.canonical(body))})
    require(len(raw)<=MAX_FILE,'Archive budget')
    return raw


def parse_envelope(raw):
    require(0<len(raw)<=MAX_FILE,'Archive size')
    obj=d.contract.strict_load(raw.decode('utf-8'));exact(obj,'body sha256')
    require(d.canonical(obj)==raw and d.digest(d.canonical(obj['body']))==obj['sha256'],'Archive digest mismatch')
    b=obj['body'];require(type(b) is dict,'Store body')
    schema=b.get('schema');require(schema in (SCHEMA,ORIGIN_SCHEMA,E1_SCHEMA),'Store schema')
    exact(b,'schema current previous' + (' origin' if schema in (ORIGIN_SCHEMA,E1_SCHEMA) else ''))
    c=unseal(b['current']);p=None if b['previous'] is None else unseal(b['previous'])
    if p is None: require(c['revision']==1,'Missing predecessor')
    origin=b.get('origin')
    require(all(x is None or ('e1_binding' in x['receipt'])==(schema==E1_SCHEMA) for x in (c,p)),'E1 schema mismatch')
    if c['receipt']['d1_receipt']['renderer']=='centric-evolution-b':
        require(schema==ORIGIN_SCHEMA,'Centric requires explicit Genesis origin')
    if schema in (ORIGIN_SCHEMA,E1_SCHEMA):
        g.validate(origin,(c,p))
        require(schema==E1_SCHEMA or not ({'e1_fork','e2a_fork','e2c_fork'} & origin['intent'].keys()),'E1 fork cannot downgrade')
        if schema==E1_SCHEMA:
            import digest_stateful_binding as sb
            stateful=c['receipt']['d1_receipt']['renderer']=='studio37'; intent=origin['intent']
            require(not (('e1_fork' in intent and stateful) or ('e2a_fork' in intent and not stateful)),'Fork renderer mismatch')
            require((intent['source'] is None)==(not bool({'e1_fork','e2a_fork','e2c_fork'} & intent.keys())),'Explicit E1 fork intent required')
            for x in (c,p):
                if x is not None and stateful and 'e2b_pin' not in intent:
                    require(x['receipt']['e1_binding']['schema']==(sb.FORK_SCHEMA if x['revision']==1 and 'e2a_fork' in intent else sb.SCHEMA),'Stateful fork origin mismatch')
            for x in (c,p):
                if x is not None and x['revision']==1 and 'e1_fork' not in origin['intent']:
                    mark=x['receipt']['e1_binding']['watermark']
                    require(mark is None or mark['revision']==1,'E1 genesis watermark revision')
            if 'e1_fork' in origin['intent']:
                import digest_e1_binding as e
                for x in (c,p):
                    if x is not None and x['revision']>1:e.observed_follows(origin['intent']['e1_fork']['floor'],x['receipt']['e1_binding'],x['revision']-1)
    else:
        require(all(x is None or 'origin_binding' not in x['receipt'] for x in (c,p)),'Origin stripped')
    if p is not None:follows(p,c,origin)
    return c,p,origin


def parse(raw):
    c,p,_=parse_envelope(raw);return c,p


class Store:
    """CAS on whole archive hash. Local cooperating POSIX processes only."""
    def __init__(self, directory):
        self.directory=Path(directory).resolve(strict=True)
        require(self.directory.is_dir(),'Explicit existing directory required')
        self.path=self.directory/'live.json'
        self.lock=self.directory/'live.lock'

    @contextmanager
    def locked(self):
        fd=os.open(self.lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            require(stat.S_ISREG(os.fstat(fd).st_mode),'Invalid lock')
            fcntl.flock(fd,fcntl.LOCK_EX)
            yield
        finally: os.close(fd)

    def _read(self):
        try: fd=os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        except FileNotFoundError: return None
        with os.fdopen(fd,'rb') as f:
            require(stat.S_ISREG(os.fstat(f.fileno()).st_mode),'Invalid archive type')
            raw=f.read(MAX_FILE+1)
        return raw

    def read(self):
        with self.locked():
            raw=self._read()
            if raw is None: return None
            c,p,origin=parse_envelope(raw)
            out={'current':c,'previous':p,'archive_sha256':d.digest(raw)}
            if origin is not None: out['origin']=origin
            return out

    def _sync_directory(self):
        fd=os.open(self.directory,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)

    def _replace(self,raw):
        fd,name=tempfile.mkstemp(prefix='.digest-save-',dir=self.directory)
        try:
            with os.fdopen(fd,'wb') as f:
                f.write(raw); f.flush(); os.fsync(f.fileno())
            # Validate actual on-disk staged bytes before replacement.
            staged=Path(name).read_bytes(); require(staged==raw,'Staged bytes mismatch'); parse(staged)
            os.replace(name,self.path)
            try: self._sync_directory()
            except OSError as e: raise UncertainCommit('Replacement visible; durability uncertain; reopen and reconcile') from e
        finally:
            Path(name).unlink(missing_ok=True)

    def save(self,snapshot,*,expected_archive_sha256,origin_intent=None):
        new=seal(snapshot)
        with self.locked():
            raw=self._read()
            if raw is None:
                if expected_archive_sha256 is not None: raise Conflict('Archive missing')
                require(snapshot['revision']==1,'First revision must be genesis')
                previous=None
                origin=None if origin_intent is None else g.finalize(origin_intent,snapshot)
            else:
                current,_,origin=parse_envelope(raw)
                same=seal(current)==new
                if not same and d.digest(raw)!=expected_archive_sha256: raise Conflict('Archive changed')
                if origin_intent is not None and (origin is None or origin['intent']!=origin_intent):
                    raise Conflict('Origin mutation forbidden')
                if same:
                    # exact latest retry; do not rewrite, reconcile durability
                    try: self._sync_directory()
                    except OSError as e: raise UncertainCommit('Retry durability uncertain') from e
                    return {'archive_sha256':d.digest(raw),'changed':False}
                follows(current,snapshot,origin); previous=seal(current)
            out=archive(new,previous,origin=origin);parse(out);self._replace(out)
            return {'archive_sha256':d.digest(out),'changed':True}

    def inspect_previous(self):
        """Explicit salvage only, even if current record/hash is damaged.
        No activation, no deletion; recovered record is untrusted until reviewed.
        Entire unreadable archive requires external backup.
        """
        with self.locked():
            raw=self._read();require(raw is not None and 0<len(raw)<=MAX_FILE,'Missing/oversized archive')
            obj=d.contract.strict_load(raw.decode('utf-8'));exact(obj,'body sha256')
            b=obj['body'];require(b.get('schema')==SCHEMA,'Origin archive requires verified backup; no detached salvage')
            exact(b,'schema current previous')
            previous=unseal(b['previous']);require('origin_binding' not in previous['receipt'],'Origin stripped')
            return previous
