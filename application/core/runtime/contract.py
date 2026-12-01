"""Provisional synthetic-only input and single-file last-good transaction."""
import hashlib, io, json, os, re, tempfile, zipfile
from pathlib import Path
LABELS=('RELEASES','COMMITS','MERGES','BUILDS','REVISIONS','TEST SESSIONS','PROJECTS','ACTIVITIES')
PHASES=('FINAL','PENDING','CANDIDATE','STAGING','UNVERIFIED')
IDS=tuple(f'lab-nucleus-{n:02}' for n in range(8))
NAMES=('development-garden.svg','study37-state.json','report.json')
def canonical(value): return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def digest(data): return hashlib.sha256(data).hexdigest()
def strict_load(data):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d: raise ValueError('Duplicate JSON key: '+k)
            d[k]=v
        return d
    def bad(s): raise ValueError('Invalid JSON constant: '+s)
    return json.loads(data,object_pairs_hook=pairs,parse_constant=bad)
def validate(doc):
    if not isinstance(doc,dict) or set(doc)!={'schema','fixture','counts','nuclei'} or doc['schema']!='studio37-lab-input/0.1' or doc['fixture']!='SYNTHETIC_NOT_LIVE': raise ValueError('Invalid input envelope')
    c=doc['counts']; rows=doc['nuclei']
    if not isinstance(c,dict) or set(c)!=set(LABELS) or any(type(v) is not int or v<0 or v>10**9 for v in c.values()) or c['PROJECTS']!=8: raise ValueError('Invalid eight counters')
    if not isinstance(rows,list) or len(rows)!=8: raise ValueError('Expected eight nuclei')
    checked={}
    for r in rows:
        if not isinstance(r,dict) or set(r)!={'id','pid','phase','observed','cycles','mixed'}: raise ValueError('Invalid nucleus')
        pid=r['pid']; n=r['observed']; cycles=r['cycles']
        if type(pid) is not int or not 0<=pid<8 or r['id']!=IDS[pid] or pid in checked or r['phase'] not in PHASES or type(n) is not int or type(cycles) is not int or not 0<=cycles<=n<=10**9 or type(r['mixed']) is not bool: raise ValueError('Invalid nucleus fields')
        checked[pid]=r
    ordered=[checked[i] for i in range(8)]
    return ({k:c[k] for k in LABELS},{r['id']:r['pid'] for r in ordered},{r['id']:{'observed':r['observed'],'cycles':r['cycles']} for r in ordered},{r['id']:r['phase'] for r in ordered},{r['id']:r['mixed'] for r in ordered})
def bundle_bytes(svg,state,report):
    state_bytes=canonical(state); report={**report,'state_sha256':digest(state_bytes),'public_candidate_svg_sha256':digest(svg),'publication_authorized':False}
    files={NAMES[0]:svg,NAMES[1]:state_bytes,NAMES[2]:canonical(report)}
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_STORED) as z:
        for name in NAMES:
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));z.writestr(info,files[name])
    return b.getvalue()
def read_bundle(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist())!=3 or set(z.namelist())!=set(NAMES) or any(i.file_size>6_000_000 for i in z.infolist()): raise ValueError('Invalid bundle contents')
        svg,state,report=(z.read(n) for n in NAMES)
    st=strict_load(state); rep=strict_load(report)
    if not isinstance(st,dict) or not isinstance(rep,dict) or rep.get('state_sha256')!=digest(state) or rep.get('public_candidate_svg_sha256')!=digest(svg) or rep.get('publication_authorized') is not False: raise ValueError('Last-good checksum mismatch')
    return svg,st,rep
def commit(path,data):
    path=Path(path);read_bundle(data)
    if path.exists():
        existing=path.read_bytes();read_bundle(existing)
        if existing==data: return False
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.last-good-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
    return True
