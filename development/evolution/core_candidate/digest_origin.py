"""Versioned immutable origin for local synthetic works; hashes are not signatures."""
import re
import digest_session as d


def require(ok, msg):
    if not ok: raise ValueError(msg)


def exact(obj, names):
    require(type(obj) is dict and set(obj)==set(names.split()), 'Origin fields')


def hexval(v, n=64):
    require(type(v) is str and re.fullmatch('[0-9a-f]{%d}' % n,v) is not None, 'Origin identifier/digest')
    return v


def sha(obj): return d.digest(d.canonical(obj))


def intent(work_id, source=None, *, e1_fork=None, e2a_fork=None, e2b_pin=None, e2c_fork=None, centric_fork=None):
    out={'schema':'digest-genesis-intent/0.1','work_id':work_id,'source':source,'publication_authorized':False}
    if e1_fork is not None:out.update(schema='digest-genesis-intent/0.2-experimental',e1_fork=e1_fork)
    require(e1_fork is None or e2a_fork is None,'Mutually exclusive fork modes')
    if e2a_fork is not None:out.update(schema='digest-genesis-intent/0.3-stateful-fork-experimental',e2a_fork=e2a_fork)
    if e2b_pin is not None:
        require(e1_fork is None and e2a_fork is None and (source is None)==(e2c_fork is None),'Fixed mapping origin mode')
        out.update(schema='digest-genesis-intent/0.4-fixed-mapping-experimental',e2b_pin=e2b_pin)
    if e2c_fork is not None:
        require(e2b_pin is not None,'Mapping pin required')
        out.update(schema='digest-genesis-intent/0.5-fixed-mapping-fork-experimental',e2c_fork=e2c_fork)
    if centric_fork is not None:
        require(source is not None and all(x is None for x in (e1_fork,e2a_fork,e2b_pin,e2c_fork)),'Centric fork mode')
        out.update(schema='digest-genesis-intent/0.6-centric-historical-fork-experimental',centric_fork=centric_fork)
    validate_intent(out)
    return d.contract.strict_load(d.canonical(out))


def validate_intent(i):
    require(type(i) is dict,'Origin intent object')
    fork=i.get('schema')=='digest-genesis-intent/0.2-experimental'
    artistic=i.get('schema')=='digest-genesis-intent/0.3-stateful-fork-experimental'
    mapped=i.get('schema')=='digest-genesis-intent/0.4-fixed-mapping-experimental'
    mapped_fork=i.get('schema')=='digest-genesis-intent/0.5-fixed-mapping-fork-experimental'
    centric=i.get('schema')=='digest-genesis-intent/0.6-centric-historical-fork-experimental'
    exact(i,'schema work_id source publication_authorized'+(' e1_fork' if fork else ' e2a_fork' if artistic else ' e2b_pin e2c_fork' if mapped_fork else ' e2b_pin' if mapped else ' centric_fork' if centric else ''))
    require((fork or artistic or mapped or mapped_fork or centric or i['schema']=='digest-genesis-intent/0.1') and i['publication_authorized'] is False,'Origin schema')
    hexval(i['work_id'],32)
    p=i['source']
    if mapped or mapped_fork:
        import digest_mapping_binding as m
        require((p is None)==mapped,'Fixed mapping origin mode');m.validate_pin(i['e2b_pin'])
    if p is None:
        require(not fork and not artistic and not mapped_fork and not centric,'Fork source required');return
    exact(p,'source_archive_sha256 source_work_id source_revision source_commit_id source_commit_receipt_sha256 source_session_sha256 source_svg_sha256 source_state_sha256 source_origin_sha256 draft_sha256')
    for k in ('source_archive_sha256','source_commit_receipt_sha256','source_session_sha256','source_svg_sha256','draft_sha256'): hexval(p[k])
    for k in ('source_state_sha256','source_origin_sha256'):
        if p[k] is not None: hexval(p[k])
    hexval(p['source_commit_id'],32); hexval(p['source_work_id'],32)
    require(p['source_work_id']!=i['work_id'],'Self fork')
    require(type(p['source_revision']) is int and p['source_revision']>0,'Source revision')
    if centric:
        f=i['centric_fork'];exact(f,'source_artistic_revision')
        hexval(p['source_state_sha256']);hexval(p['source_origin_sha256'])
        require(type(f['source_artistic_revision']) is int and f['source_artistic_revision']==p['source_revision'],'Only Centric root historical source qualified')
        require(p['draft_sha256']==p['source_session_sha256'],'Historical draft identity')
    if fork:
        import digest_e1_binding as e
        require(i['source'] is not None,'E1 fork source required')
        f=i['e1_fork'];exact(f,'historical_binding_sha256 floor floor_revision floor_commit_id')
        hexval(f['historical_binding_sha256']);hexval(f['floor_commit_id'],32)
        require(type(f['floor_revision']) is int and f['floor_revision'] in (i['source']['source_revision'],i['source']['source_revision']+1),'Fork floor revision')
        if f['floor_revision']==i['source']['source_revision']:require(f['floor_commit_id']==i['source']['source_commit_id'],'Fork floor commit')
        else:require(f['floor_commit_id']!=i['source']['source_commit_id'],'Fork floor commit')
        e.validate_floor(f['floor'])
    if artistic:
        import digest_stateful_binding as b
        f=i['e2a_fork'];exact(f,'historical_binding_sha256 artistic_floor source_instance')
        hexval(f['historical_binding_sha256']);hexval(p['source_state_sha256']);hexval(p['source_origin_sha256'])
        require(p['draft_sha256']==p['source_session_sha256'],'Historical draft identity')
        b.validate_floor(f['artistic_floor']);b.dataset(0,f['source_instance'])

    if mapped_fork:
        import digest_stateful_binding as b
        f=i['e2c_fork'];exact(f,'historical_binding_sha256 artistic_floor')
        hexval(f['historical_binding_sha256']);hexval(p['source_origin_sha256'])
        require(p['draft_sha256']==p['source_session_sha256'],'Historical draft identity')
        if i['e2b_pin']['renderer']=='studio37':
            hexval(p['source_state_sha256']);b.validate_floor(f['artistic_floor'])
        else:require(p['source_state_sha256'] is None and f['artistic_floor'] is None,'Stateless fork memory')


def binding(i, first=None):
    return {'intent_sha256':sha(i),'first_commit_receipt_sha256':None if first is None else sha(first)}


def validate_binding(b, revision):
    exact(b,'intent_sha256 first_commit_receipt_sha256'); hexval(b['intent_sha256'])
    if revision==1: require(b['first_commit_receipt_sha256'] is None,'Genesis cannot refer to itself')
    else: hexval(b['first_commit_receipt_sha256'])


def finalize(i, snapshot):
    validate_intent(i)
    require(snapshot['revision']==1,'Origin requires first commit')
    out={'schema':'digest-genesis-origin/0.1','intent':i,'first_commit_receipt':snapshot['commit_receipt']}
    validate(out,[snapshot]); return d.contract.strict_load(d.canonical(out))


def validate(o, snapshots):
    exact(o,'schema intent first_commit_receipt'); require(o['schema']=='digest-genesis-origin/0.1','Origin envelope schema')
    i=o['intent']; validate_intent(i); c=o['first_commit_receipt']
    exact(c,'schema work_id commit_id parent_commit_id revision base_live_revision draft_revision approval_id preview_id preview_receipt_sha256 session_sha256 svg_sha256 state_sha256 publication_authorized')
    require(c['schema']=='digest-local-commit/0.1' and c['publication_authorized'] is False,'Genesis receipt schema')
    require(c['work_id']==i['work_id'] and type(c['revision']) is int and c['revision']==1 and type(c['base_live_revision']) is int and c['base_live_revision']==0 and c['parent_commit_id'] is None,'Genesis receipt identity')
    require(type(c['draft_revision']) is int and c['draft_revision']>=1,'Genesis draft revision')
    for k in ('commit_id','approval_id','preview_id'): hexval(c[k],32)
    for k in ('preview_receipt_sha256','session_sha256','svg_sha256'): hexval(c[k])
    if c['state_sha256'] is not None: hexval(c['state_sha256'])
    if i['source'] is not None: require(c['session_sha256']==i['source']['draft_sha256'],'Fork first draft mismatch')
    if 'e2a_fork' in i or 'e2c_fork' in i or 'centric_fork' in i:
        p=i['source'];require((c['session_sha256'],c['svg_sha256'],c['state_sha256'])==(p['source_session_sha256'],p['source_svg_sha256'],p['source_state_sha256']),'Historical first artifact mismatch')
    for snap in snapshots:
        if snap is None: continue
        n=snap['revision']; require(snap['receipt']['work_id']==i['work_id'],'Origin work mismatch')
        require(snap['receipt'].get('origin_binding')==binding(i,None if n==1 else c),'Origin binding mismatch')
        if n==1: require(snap['commit_receipt']==c,'Genesis receipt mismatch')
        is_centric=snap['receipt']['d1_receipt']['renderer']=='centric-evolution-b'
        require('centric_fork' not in i or is_centric,'Centric fork renderer mismatch')
        if is_centric:
            require('e1_binding' not in snap['receipt'] and i['schema'] in ('digest-genesis-intent/0.1','digest-genesis-intent/0.6-centric-historical-fork-experimental'),'Centric origin mode')
            require((i['source'] is None)==('centric_fork' not in i),'Explicit Centric fork origin required')
            offset=0 if i['source'] is None else i['centric_fork']['source_artistic_revision']-1
            require(snap['state']['revision']==n+offset,'Centric artistic revision offset mismatch')
        if 'e1_fork' in i and n==1:
            import digest_e1_binding as e
            f=i['e1_fork'];historical=snap['receipt'].get('e1_binding')
            require(historical is not None and sha(historical)==f['historical_binding_sha256'],'Historical E1 binding mismatch')
            e.observed_follows(historical,f['floor'],f['floor_revision']-i['source']['source_revision'])
        if 'e2a_fork' in i:
            import digest_stateful_binding as b
            f=i['e2a_fork']; bound=snap['receipt'].get('e1_binding',{})
            require(bound.get('schema')==(b.FORK_SCHEMA if n==1 else b.SCHEMA),'Stateful fork binding mismatch')
            require(bound['dataset']['source']['instance']==f['source_instance'],'Fork source namespace mismatch')
            if n==1:
                require(bound['source_revision']==i['source']['source_revision'] and sha(b.historical_binding(bound))==f['historical_binding_sha256'],'Historical binding mismatch')
                require(b.floor(snap['state'])==f['artistic_floor'],'Historical floor mismatch')
            else:
                anchor=d.load(snap['session'],expected_sha256=d.digest(snap['session']))['anchor']
                b.check_floor(f['artistic_floor'],b.floor(anchor['state']))
        import digest_mapping_binding as m
        bound=snap['receipt'].get('e1_binding',{})
        require(('e2b_pin' in i)==(bound.get('schema') in m.SCHEMAS),'Mapping origin mode mismatch')
        if 'e2b_pin' in i:
            m.check_pin(bound,i['e2b_pin'])
            require(bound['schema']==(m.FORK_SCHEMA if 'e2c_fork' in i and n==1 else m.SCHEMA),'Mapping fork binding mismatch')
        if 'e2c_fork' in i:
            import digest_stateful_binding as b
            f=i['e2c_fork']
            if n==1:
                require(bound['source_revision']==i['source']['source_revision'] and sha(m.historical_binding(bound))==f['historical_binding_sha256'],'Historical mapping binding mismatch')
                require((None if snap['state'] is None else b.floor(snap['state']))==f['artistic_floor'],'Historical mapping floor mismatch')
            elif f['artistic_floor'] is not None:
                anchor=d.load(snap['session'],expected_sha256=d.digest(snap['session']))['anchor']
                b.check_floor(f['artistic_floor'],b.floor(anchor['state']))
        if n==2: require(snap['parent_commit_id']==c['commit_id'],'Genesis parent mismatch')
