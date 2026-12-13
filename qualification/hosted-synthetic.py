#!/usr/bin/env python3
"""Only public synthetic fixture generation; never reads DES private kit.
Actual integrated Recovery main render/publish with local Git transport adapter.
No actual hosted run or production authority is implied by running this locally.
"""
import base64,contextlib,io,json,os,socket,sys,tempfile
from pathlib import Path
from unittest.mock import patch
dg,db,seedrepo,profilerepo,out=map(lambda x:Path(x).resolve(),sys.argv[1:6])
sys.path[:0]=[str(db),str(db/'mc01-i4-kit/tests'),str(dg/'runtime'),str(dg)]
os.chdir(db)
os.environ['GIT_ALLOW_PROTOCOL']='file'
def no_net(*args,**kwargs):raise RuntimeError('network prohibited')
socket.socket.connect=no_net;socket.socket.connect_ex=no_net;socket.create_connection=no_net
from test_mc01_prod_runtime import Runtime
from test_recovery_operational import bare
from test_mc01_i3_prepare import AFTER,RECON
from test_mc01_rb import ZERO
from mc01_candidate import pin
from mc01_prod_runtime import consumer_state
from mc01_recovery import STATE,SNAPSHOT
from snapshot_output import git
from recovery_git import GitFiles
from snapshot_provider import sha
from development.spathiphyllum import recovery_hosted as h
from memory import Blocked
assert h.read_state is consumer_state
seedpin='9f47a9f9501ab21c8c95ffa9a47f66f31158ca64'
seed=git(seedrepo,'show',seedpin+':'+SNAPSHOT)
assert sha(seed)=='c03474f2111219fc9a6cf46559047a09f50aaaf38af7ad8b8638cfa70c5ef079'
head='7da8e502386efaaa3cc547b5bb423dcf6ce0ee64'
assert git(dg,'rev-parse','HEAD').decode().strip()==head
assert git(db,'rev-parse','HEAD').decode().strip()=='14fa3fed5d04cb7c63220051c19d3bf200a6cfad'
with tempfile.TemporaryDirectory(prefix='c2-public-synthetic-') as tmp:
    root=Path(tmp);(root/'seed.json').write_bytes(seed)
    os.environ['RECOVERY_SEED_FILE']=str(root/'seed.json')
    old=os.getcwd();os.chdir(db)
    f=Runtime('test_entrypoint_native_increment_revocation_and_renewal')
    try:
        f.setUp()
        # A2 test uses synthetic origin/boundary fixtures only.
        dbremote=bare(root,'data');garden=bare(root,'garden');profile=bare(root,'profile')
        def mirror(dest,source,commit,ref):
            git(dest,'fetch','--depth=1','--no-tags',str(source),commit)
            git(dest,'update-ref',ref,commit)
        mirror(dbremote,seedrepo,seedpin,'refs/heads/fixture-seed')
        mirror(profile,profilerepo,h.PROFILE_SEED,'refs/heads/main')
        ports={'BeerBelgio/DataBrag':dbremote,'BeerBelgio/DiGEST':garden,'BeerBelgio/BeerBelgio':profile}
        serial=[0]
        @contextlib.contextmanager
        def local_workspace(locator,token=None,*,metadata_token=None):
            assert locator in ports
            assert token in (None,'SYNTHETIC_RENDERER','SYNTHETIC_PUBLISHER')
            assert metadata_token in ('SYNTHETIC_RENDERER','SYNTHETIC_READER')
            assert token!='SYNTHETIC_PUBLISHER' or locator=='BeerBelgio/BeerBelgio'
            assert token!='SYNTHETIC_RENDERER' or locator=='BeerBelgio/DiGEST'
            serial[0]+=1
            yield bare(root,'work-'+str(serial[0])),str(ports[locator]),git
        def env_request():
            tip,files=f.s.current();core=consumer_state(files)
            mirror(dbremote,f.s.address,tip,h.STORAGE)
            oh,of=f.o.current();mirror(dbremote,f.o.address,oh,'refs/heads/snapshot-output')
            assert core['public_head']==oh and of[SNAPSHOT]==files[SNAPSHOT]
            q=dict(commit=tip,pin=core['snapshot'],authority=core['authority'],standing=core['standing'])
            assert q['authority']==f.e['RECOVERY_AUTHORITY_SHA256'] and q['standing']==f.e['RECOVERY_STANDING_SHA256']
            event=root/'event.json';event.write_text(json.dumps(dict(sender={'id':511},inputs=q)))
            output=root/'github-output';output.write_text('')
            e=dict(GITHUB_REPOSITORY='BeerBelgio/DiGEST',GITHUB_REPOSITORY_ID=h.REPOSITORY_ID,GITHUB_REF='refs/heads/main',GITHUB_WORKFLOW_REF=h.WORKFLOW,GITHUB_SHA=head,GITHUB_WORKFLOW_SHA=head,RECOVERY_DG_HEAD=head,GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_RUN_ATTEMPT='1',RECOVERY_MODE='live',RECOVERY_ALLOW_LIVE='yes',RECOVERY_RENDER_SENDER_ID='511',RECOVERY_AUTHORITY_SHA256=q['authority'],RECOVERY_STANDING_ENABLED='yes',RECOVERY_STANDING_B64=f.e['RECOVERY_STANDING_B64'],RECOVERY_STANDING_SHA256=q['standing'],GITHUB_EVENT_PATH=str(event),GITHUB_OUTPUT=str(output),GH_TOKEN='SYNTHETIC_RENDERER',RECOVERY_READ_TOKEN='SYNTHETIC_READER')
            return e,q,core
        def call(mode,e):
            buf=io.StringIO()
            with patch.dict(os.environ,e),patch.object(h,'github_workspace',side_effect=local_workspace),patch.object(h,'now',return_value=f.svc.at),contextlib.redirect_stdout(buf):
                h.main(mode)
            return buf.getvalue().strip().splitlines()[-1]
        def cycle(want):
            e,q,core=env_request()
            # Negative independently pinned authority before any Git I/O.
            before=serial[0]
            try:call('render',dict(e,RECOVERY_AUTHORITY_SHA256='f'*64))
            except Blocked:pass
            else:raise AssertionError('invalid authority admitted')
            assert serial[0]==before
            assert call('render',e)=='RENDERED'
            renderhead=(root/'github-output').read_text().split('render_head=')[-1].strip()
            pub=dict(e,GH_TOKEN='SYNTHETIC_PUBLISHER',RECOVERY_RENDER_HEAD=renderhead)
            assert call('publish',pub)=='PUBLISHED_SYNTHETIC'
            assert call('render',e)=='REPLAY'
            assert call('publish',pub)=='SVG_NOOP'
            assert f.val()==want
            return {'render':'RENDERED','publish':'PUBLISHED_SYNTHETIC_LOCAL_ONLY','replay':'REPLAY','noop':'SVG_NOOP','metrics':want}
        f.apply(ZERO,f.cc);f.f.x.add_first();f.apply(AFTER,f.cc)
        before=f.val();assert (before['MERGES'],before['COMMITS'])==(120,1372)
        first=cycle(before)
        prior=consumer_state(f.s.current()[1])['credits']
        rev=dict(f.cc,generation=2,previous=pin(f.cc),status='REVOKED')
        f.f.x.add_second();_,status=f.apply(RECON,rev)
        assert status=='REVOKED_OR_EXPIRED'
        after=f.val();assert (after['MERGES'],after['COMMITS'])==(121,1372)
        core=consumer_state(f.s.current()[1])
        assert core['credits']['COMMITS']==prior['COMMITS'] and all(core['credits']['MERGES'].get(k)==v for k,v in prior['MERGES'].items())
        second=cycle(after)
        report=dict(scope='PUBLIC_SYNTHETIC_LOCAL_GIT_ONLY',actual_main='PASS',first=first,revoked=second,credits_preserved=True,publication_authorized=False)
        out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('SYNTHETIC FULL RECOVERY MAIN PASS / NO LIVE WRITES')
    finally:
        f.doCleanups();os.chdir(old)
