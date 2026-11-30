"""D3c2 advisory inventory of explicit, independently pinned local backups.
No writes, activation, deletion or authentication. Trusted POSIX directories.
"""
import os
from pathlib import Path
import re
import stat
import digest_session as d
import digest_store as s
import digest_recovery as r

MAX_ENTRIES = 128
MAX_SCAN_BYTES = 128 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def plan(directory, catalog, *, keep_latest=2, soft_budget=64*1024*1024):
    """Catalog entries: {name,sha256,pinned}; hashes from separate trusted receipts.

    Latest means revision, not timestamp. All copies of pinned/latest revisions
    stay protected. A discrepancy holds every recommendation. An older valid
    backup only becomes a review candidate, never a deletion authorization.
    Counts are logical bytes, not measured physical storage or disaster safety.
    """
    require(type(catalog) is list and len(catalog)<=MAX_ENTRIES,'Catalog budget')
    require(type(keep_latest) is int and 2<=keep_latest<=MAX_ENTRIES,'Keep at least two')
    require(type(soft_budget) is int and 0<soft_budget<=MAX_SCAN_BYTES,'Budget range')
    expected={}
    for row in catalog:
        require(type(row) is dict and set(row)=={'name','sha256','pinned'},'Catalog fields')
        n,h,p=row['name'],row['sha256'],row['pinned']
        require(type(n) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.json',n) is not None and n!='live.json','Backup filename')
        require(type(h) is str and re.fullmatch('[a-f0-9]{64}',h) is not None and type(p) is bool,'Catalog digest/pin')
        require(n not in expected,'Duplicate catalog name')
        expected[n]=dict(row)
    folder=Path(directory)
    require(not folder.is_symlink() and folder.is_dir(),'Explicit backup directory')
    folder=folder.resolve(strict=True)
    entries={}
    with os.scandir(folder) as it:
        for entry in it:
            require(len(entries)<MAX_ENTRIES,'Directory entry budget')
            entries[entry.name]=entry.stat(follow_symlinks=False)
    require(not {'live.json','live.lock'} & set(entries),'Not an active work directory')
    issues=[]; rows=[]; seen={}; conflicts=set(); work_rows={}; origins={}; e1_seen={}; artistic_seen={}; artistic_origins={}; modes={}
    def issue(name, reason):issues.append({'name':name,'reason':reason})
    for name in sorted(set(entries)-set(expected)):
        issue(name,'ORPHAN_TEMP' if name.startswith(('.digest-export-','.digest-save-')) else 'UNREGISTERED')
    logical=sum(st.st_size for st in entries.values() if stat.S_ISREG(st.st_mode))
    scan=sum(entries[n].st_size for n in expected if n in entries and stat.S_ISREG(entries[n].st_mode))
    require(scan<=MAX_SCAN_BYTES,'Scan byte budget')
    for n,row in sorted(expected.items()):
        st=entries.get(n)
        if st is None:
            issue(n,'MISSING');continue
        if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=s.MAX_FILE:
            issue(n,'UNSAFE_TYPE_OR_SIZE');continue
        try:
            raw=r.read_backup(folder/n,expected_sha256=row['sha256'])
            after=(folder/n).lstat()
            if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
                issue(n,'CHANGED_DURING_SCAN');continue
            c,p,origin=s.parse_envelope(raw)
            wid=c['receipt']['work_id'];rev=c['revision']
            origin_sha=None if origin is None else d.digest(d.canonical(origin))
            if wid in origins and origins[wid]!=origin_sha:
                conflicts.add(wid)
            origins[wid]=origin_sha
            mapped=origin is not None and 'e2b_pin' in origin['intent']
            mode='e1_binding' in c['receipt']
            artistic=mode and c['receipt']['d1_receipt']['renderer']=='studio37'
            mode_key=(mode,artistic,mapped)
            if wid in modes and modes[wid]!=mode_key:conflicts.add(wid)
            modes[wid]=mode_key
            if artistic or mapped:artistic_origins[wid]=origin
            for record in (c,p):
                if record is None:continue
                k=(wid,record['revision']);v=s.seal(record)['sha256']
                if k in seen and seen[k]!=v:conflicts.add(wid)
                seen[k]=v
                binding=record['receipt'].get('e1_binding')
                if binding is not None:
                    floor=origin['intent'].get('e1_fork')
                    if floor is not None and record['revision']==1:binding=floor['floor']
                    e1_seen.setdefault(wid,{})[record['revision']]=binding
                    if artistic or mapped:artistic_seen.setdefault(wid,{})[record['revision']]=record
            info={**row,'bytes':len(raw),'work_id':wid,'renderer':c['receipt']['d1_receipt']['renderer'],'revision':rev,'commit_id':c['commit_id'],'origin_sha256':origin_sha}
            if mode:
                binding=c['receipt']['e1_binding'];effective=e1_seen[wid][rev]['watermark']
                info.update(e1_binding_sha256=d.digest(d.canonical(binding)),effective_watermark_sha256=None if effective is None else d.digest(d.canonical(effective)))
            rows.append(info);work_rows.setdefault(wid,[]).append(info)
        except (ValueError,OSError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
            issue(n,'INVALID_OR_UNREADABLE')
    # Detect directory changes during inspection. This is a snapshot, not a lock.
    with os.scandir(folder) as it:
        for i,entry in enumerate(it):
            require(i<MAX_ENTRIES,'Directory entry budget')
            if entry.name not in entries:issue(entry.name,'NEW_DURING_SCAN')
            else:
                before=entries[entry.name]
                try:after=entry.stat(follow_symlinks=False)
                except FileNotFoundError:issue(entry.name,'VANISHED_DURING_SCAN');continue
                if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):issue(entry.name,'CHANGED_DURING_SCAN')
        # Missing known entries caught below by a bounded second name set.
    with os.scandir(folder) as it:
        names=set()
        for entry in it:
            require(len(names)<MAX_ENTRIES,'Directory entry budget');names.add(entry.name)
    for n in sorted(set(entries)-names):issue(n,'VANISHED_DURING_SCAN')
    if e1_seen:
        import digest_e1_binding as e
        for wid,observed in e1_seen.items():
            ordered=sorted(observed.items())
            try:
                if not modes[wid][2]:
                    for (a,x),(b,y) in zip(ordered,ordered[1:]):e.observed_follows(x,y,b-a)
            except (ValueError,TypeError,KeyError):issue(wid,'OBSERVED_E1_CONTINUITY_CONFLICT')
    if artistic_seen:
        import digest_stateful_binding as sb
        import digest_mapping_binding as m
        for wid,observed in artistic_seen.items():
            try:
                for (a,x),(b,y) in zip(sorted(observed.items()),sorted(observed.items())[1:]):
                    if b==a+1:s.follows(x,y,artistic_origins[wid])
                    elif modes[wid][2]:m.observed_follows(x,y,b-a)
                    else:sb.observed_follows(x,y,b-a)
            except (ValueError,TypeError,KeyError):issue(wid,'OBSERVED_ARTISTIC_CONTINUITY_CONFLICT')
    for wid in sorted(conflicts):issue(wid,'OBSERVED_LINEAGE_CONFLICT')
    for group in work_rows.values():
        latest=set(sorted({row['revision'] for row in group},reverse=True)[:keep_latest])
        pinned={row['revision'] for row in group if row['pinned']}
        for row in group:
            row['decision']='HOLD' if issues else 'KEEP_PINNED' if row['revision'] in pinned else 'KEEP_RECENT' if row['revision'] in latest else 'REVIEW_OLDER'
    body={'schema':'digest-retention-plan/0.3-experimental' if e1_seen else 'digest-retention-plan/0.2','policy':{'keep_latest':keep_latest,'soft_budget':soft_budget},'catalog_sha256':d.digest(d.canonical(sorted(expected.values(),key=lambda x:x['name']))),'logical_bytes':logical,'over_soft_budget':logical>soft_budget,'entries':rows,'issues':sorted(issues,key=lambda x:(x['name'],x['reason'])),'status':'HOLD' if issues else 'REVIEW','deletion_authorized':False,'publication_authorized':False}
    return {'body':body,'sha256':d.digest(d.canonical(body))}
