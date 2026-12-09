"""D3c1 isolated checkpoint transport. Trusted local POSIX storage only.
No automatic activation, destructive restore, renderer invocation or cleanup.
"""
import os
from pathlib import Path
import stat
import tempfile
import digest_session as d
import digest_store as s


class RecoveryConflict(ValueError):
    pass


def _verified(raw, expected_sha256):
    if type(raw) is not bytes or not 0 < len(raw) <= s.MAX_FILE:
        raise ValueError('Invalid checkpoint byte budget')
    if type(expected_sha256) is not str or d.digest(raw) != expected_sha256:
        raise ValueError('Checkpoint digest mismatch')
    return s.parse(raw)


def _description(raw, current, previous):
    origin=s.parse_envelope(raw)[2]
    binding=current['receipt'].get('e1_binding')
    return {'schema':('digest-checkpoint-receipt/0.3-experimental' if binding is not None else 'digest-checkpoint-receipt/0.2' if origin is not None else 'digest-checkpoint-receipt/0.1'),
            **({} if binding is None else {'e1_binding_sha256':d.digest(d.canonical(binding)), 'watermark_sha256':None if binding['watermark'] is None else d.digest(d.canonical(binding['watermark'])), 'fork_continuity_sha256':None if not ({'e1_fork','e2a_fork','e2c_fork'} & origin['intent'].keys()) else d.digest(d.canonical(origin['intent'].get('e1_fork',origin['intent'].get('e2a_fork',origin['intent'].get('e2c_fork')))))}),
            **({} if origin is None else {'origin_sha256':d.digest(d.canonical(origin))}),
            'archive_sha256':d.digest(raw),'bytes':len(raw),
            'work_id':current['receipt']['work_id'],
            'renderer':current['receipt']['d1_receipt']['renderer'],
            'revision':current['revision'],'commit_id':current['commit_id'],
            'previous_revision':None if previous is None else previous['revision'],
            'previous_commit_id':None if previous is None else previous['commit_id'],
            'publication_authorized':False}


def inspect(raw, *, expected_sha256):
    c,p=_verified(raw,expected_sha256)
    return _description(raw,c,p)


def capture(directory, *, expected_archive_sha256):
    """Capture the exact revision observed by the caller, not whatever is latest."""
    store=s.Store(directory)
    with store.locked():
        raw=store._read()
        if raw is None:raise RecoveryConflict('No confirmed archive')
        c,p=_verified(raw,expected_archive_sha256)
        return {'archive':raw,'receipt':_description(raw,c,p)}


def read_backup(path, *, expected_sha256):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise ValueError('Not a regular checkpoint file')
        raw=f.read(s.MAX_FILE+1)
    _verified(raw,expected_sha256)
    return raw


def _sync(directory):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def export_file(raw, path, *, expected_sha256):
    """Publish a verified backup without replacing even an identical existing file."""
    receipt=inspect(raw,expected_sha256=expected_sha256)
    path=Path(path);directory=path.parent.resolve(strict=True);target=directory/path.name
    if not directory.is_dir() or target.name in ('live.json','live.lock'):
        raise ValueError('Choose a separate backup filename')
    fd,name=tempfile.mkstemp(prefix='.digest-export-',dir=directory)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if read_backup(name,expected_sha256=expected_sha256)!=raw:raise ValueError('Staged export mismatch')
        # Atomic no-clobber publication in the same directory. Existing file or
        # symlink causes FileExistsError, even under a competing export.
        os.link(name,target,follow_symlinks=False)
        try:_sync(directory)
        except OSError as e:raise s.UncertainCommit('Backup visible; directory sync uncertain; inspect explicitly') from e
    finally:
        Path(name).unlink(missing_ok=True)
    return receipt


def restore_copy(raw, directory, *, expected_sha256, expected_work_id, expected_revision, source_retired):
    """Recover exact archive to a separate empty destination, never overwrite.

    source_retired is caller's explicit assertion, not a proof of global exclusivity.
    Only the exact existing archive is an idempotent recovery retry. No migration.
    """
    c,p=_verified(raw,expected_sha256)
    receipt=_description(raw,c,p)
    if (source_retired is not True or type(expected_revision) is not int or
            receipt['revision']!=expected_revision or receipt['work_id']!=expected_work_id):
        raise RecoveryConflict('Explicit retirement, work and revision confirmation required')
    store=s.Store(directory)
    with store.locked():
        # Refuse unrelated files and orphan temp files; keep them for review.
        if any(x.name not in ('live.json','live.lock') for x in store.directory.iterdir()):
            raise RecoveryConflict('Recovery destination contains other files')
        prior=store._read()
        if prior is not None:
            if prior!=raw:raise RecoveryConflict('Destination already has a different archive; not overwritten')
            try:store._sync_directory()
            except OSError as e:raise s.UncertainCommit('Recovery retry durability uncertain') from e
            return {**receipt,'changed':False}
        # Same verified bytes, same lock and atomic replacement mechanism as D3a.
        store._replace(raw)
        try:
            actual=store._read()
        except OSError as e:
            raise s.UncertainCommit('Recovery written; readback uncertain; inspect explicitly') from e
        if actual!=raw:raise s.UncertainCommit('Recovered archive differs; inspect explicitly')
        return {**receipt,'changed':True}


def fork_plan(raw, *, expected_sha256, revision):
    """Prepare a new D1 draft from selected checkpoint; does not create/approve it.

    Provenance is returned separately for review. D2 has no persistent branch
    provenance field yet, so this is deliberately not a committed branch API.
    """
    c,p=_verified(raw,expected_sha256)
    if type(revision) is not int:raise ValueError('Explicit integer revision required')
    selected=next((x for x in (c,p) if x is not None and x['revision']==revision),None)
    if selected is None:raise RecoveryConflict('Requested revision not retained in backup')
    if 'e1_binding' in selected['receipt']:
        raise RecoveryConflict('E1 fork policy not accepted; explicit HOLD')
    doc=d.load(selected['session'],expected_sha256=d.digest(selected['session']))
    if doc['engine']['renderer']=='centric-evolution-b':raise RecoveryConflict('Use explicit Centric historical fork')
    anchor=None if doc['engine']['renderer']=='signal-bars' else d.make_anchor(selected['input'],selected['state'])
    draft=d.build(doc['mapping_session'],anchor)
    return {'draft':draft,'receipt':{'schema':'digest-fork-plan/0.1',
            'source_archive_sha256':expected_sha256,'source_work_id':selected['receipt']['work_id'],
            'source_revision':revision,'source_commit_id':selected['commit_id'],
            'source_svg_sha256':d.digest(selected['svg']),
            'source_state_sha256':selected['commit_receipt']['state_sha256'],
            'draft_sha256':d.digest(draft),'publication_authorized':False}}


def genesis_fork_plan(raw, *, expected_sha256, revision):
    """Source is independently verified; no lookup or recursive source dependency."""
    plan=fork_plan(raw,expected_sha256=expected_sha256,revision=revision)
    c,p,origin=s.parse_envelope(raw)
    selected=next(x for x in (c,p) if x is not None and x['revision']==revision)
    receipt=plan['receipt'];source={k:v for k,v in receipt.items() if k not in ('schema','publication_authorized')}
    source.update(source_commit_receipt_sha256=selected['commit_receipt_sha256'],
                  source_session_sha256=d.digest(selected['session']),
                  source_origin_sha256=None if origin is None else d.digest(d.canonical(origin)))
    return {'draft':plan['draft'],'source':source}


def e1_fork_plan(raw, *, expected_sha256, revision, expected_latest_revision):
    """Pinned current/previous only; not a claim of globally latest source."""
    import digest_e1_binding as e
    c,p=_verified(raw,expected_sha256);_,_,origin=s.parse_envelope(raw)
    if type(revision) is not int or type(expected_latest_revision) is not int or c['revision']!=expected_latest_revision:
        raise RecoveryConflict('Explicit pinned latest revision required')
    selected=next((x for x in (c,p) if x is not None and x['revision']==revision),None)
    if selected is None or 'e1_binding' not in selected['receipt'] or selected['receipt']['d1_receipt']['renderer']!='signal-bars':
        raise RecoveryConflict('Retained E1 Signal Bars revision required')
    historical=selected['receipt']['e1_binding']; latest=c['receipt']['e1_binding']
    # Defer recursive E1 lineage rather than conflate inherited floor ownership.
    if 'e1_fork' in origin['intent'] or 'e2b_pin' in origin['intent']:
        raise RecoveryConflict('Nested or fixed mapping E1 fork HOLD')
    draft=selected['session'];floor=e.metadata(latest)
    e.observed_follows(historical,floor,c['revision']-revision)
    source={'source_archive_sha256':expected_sha256,'source_work_id':selected['receipt']['work_id'],
        'source_revision':revision,'source_commit_id':selected['commit_id'],'source_commit_receipt_sha256':selected['commit_receipt_sha256'],
        'source_session_sha256':d.digest(draft),'source_svg_sha256':d.digest(selected['svg']),
        'source_state_sha256':selected['commit_receipt']['state_sha256'],'source_origin_sha256':d.digest(d.canonical(origin)),
        'draft_sha256':d.digest(draft)}
    continuity={'historical_binding_sha256':d.digest(d.canonical(historical)), 'floor':floor,
                'floor_revision':c['revision'],'floor_commit_id':c['commit_id']}
    return {'draft':draft,'source':source,'historical':e.metadata(historical),'continuity':continuity}


def e2a_fork_plan(raw, *, expected_sha256, revision, expected_latest_revision):
    import digest_stateful_binding as b
    c,p=_verified(raw,expected_sha256);_,_,origin=s.parse_envelope(raw)
    if type(revision) is not int or type(expected_latest_revision) is not int or c['revision']!=expected_latest_revision:
        raise RecoveryConflict('Explicit pinned latest revision required')
    selected=next((x for x in (c,p) if x is not None and x['revision']==revision),None)
    if selected is None or origin is None or origin['intent']['source'] is not None or selected['receipt'].get('e1_binding',{}).get('schema')!=b.SCHEMA:
        raise RecoveryConflict('Retained stateful E1 root revision required; nested fork HOLD')
    draft=selected['session'];historical=selected['receipt']['e1_binding']
    source={'source_archive_sha256':expected_sha256,'source_work_id':selected['receipt']['work_id'],
        'source_revision':revision,'source_commit_id':selected['commit_id'],'source_commit_receipt_sha256':selected['commit_receipt_sha256'],
        'source_session_sha256':d.digest(draft),'source_svg_sha256':d.digest(selected['svg']),
        'source_state_sha256':selected['commit_receipt']['state_sha256'],'source_origin_sha256':d.digest(d.canonical(origin)),
        'draft_sha256':d.digest(draft)}
    continuity={'historical_binding_sha256':d.digest(d.canonical(historical)),
                'artistic_floor':b.floor(selected['state']),'source_instance':historical['dataset']['source']['instance']}
    return {'draft':draft,'source':source,'historical':selected,'continuity':continuity}


def e2c_fork_plan(raw, *, expected_sha256, revision, expected_latest_revision):
    import digest_mapping_binding as m
    import digest_stateful_binding as b
    c,p=_verified(raw,expected_sha256);_,_,origin=s.parse_envelope(raw)
    if type(revision) is not int or type(expected_latest_revision) is not int or c['revision']!=expected_latest_revision:
        raise RecoveryConflict('Explicit pinned latest revision required')
    selected=next((x for x in (c,p) if x is not None and x['revision']==revision),None)
    if selected is None or origin is None or origin['intent']['source'] is not None or 'e2b_pin' not in origin['intent'] or selected['receipt'].get('e1_binding',{}).get('schema')!=m.SCHEMA:
        raise RecoveryConflict('Retained fixed mapping root required; nested fork HOLD')
    draft=selected['session'];historical=selected['receipt']['e1_binding'];pin=origin['intent']['e2b_pin'];m.check_pin(historical,pin)
    source={'source_archive_sha256':expected_sha256,'source_work_id':selected['receipt']['work_id'],
        'source_revision':revision,'source_commit_id':selected['commit_id'],'source_commit_receipt_sha256':selected['commit_receipt_sha256'],
        'source_session_sha256':d.digest(draft),'source_svg_sha256':d.digest(selected['svg']),
        'source_state_sha256':selected['commit_receipt']['state_sha256'],'source_origin_sha256':d.digest(d.canonical(origin)),
        'draft_sha256':d.digest(draft)}
    continuity={'historical_binding_sha256':d.digest(d.canonical(historical)),
                'artistic_floor':None if selected['state'] is None else b.floor(selected['state'])}
    return {'draft':draft,'source':source,'historical':selected,'continuity':continuity,'pin':pin}

def centric_fork_plan(raw, *, expected_sha256, expected_work_id, revision, expected_latest_revision):
    """Select exact retained Centric root record; no renderer invocation or writes."""
    c,p=_verified(raw,expected_sha256);_,_,origin=s.parse_envelope(raw)
    if type(revision) is not int or type(expected_latest_revision) is not int or c['revision']!=expected_latest_revision or c['receipt']['work_id']!=expected_work_id:
        raise RecoveryConflict('Explicit pinned work and checkpoint revision required')
    selected=next((x for x in (c,p) if x is not None and x['revision']==revision),None)
    if selected is None or origin is None or origin['intent']['source'] is not None or selected['receipt']['d1_receipt']['renderer']!='centric-evolution-b' or 'e1_binding' in selected['receipt']:
        raise RecoveryConflict('Retained Centric root revision required; nested fork HOLD')
    draft=selected['session']
    source={'source_archive_sha256':expected_sha256,'source_work_id':expected_work_id,
        'source_revision':revision,'source_commit_id':selected['commit_id'],
        'source_commit_receipt_sha256':selected['commit_receipt_sha256'],
        'source_session_sha256':d.digest(draft),'source_svg_sha256':d.digest(selected['svg']),
        'source_state_sha256':selected['commit_receipt']['state_sha256'],
        'source_origin_sha256':d.digest(d.canonical(origin)),'draft_sha256':d.digest(draft)}
    return {'draft':draft,'source':source,'historical':selected,
            'continuity':{'source_artistic_revision':selected['state']['revision']}}
