#!/usr/bin/env python3
"""Hosted smoke only: one synthetic v3 zero, actual Recovery main + local Git.
No I10, private archive, production token, authority issuance or release event.
"""
import contextlib, io, json, os, socket, sys, hashlib
from pathlib import Path
from unittest.mock import patch
from test_mc01_prod_r2_persistent import Persistent
from mc01_prod_runtime import consumer_state
from mc01_prod_milestone import validate_snapshot
from mc01_recovery import STATE, SNAPSHOT
from snapshot_provider import sha, encode
from snapshot_output import git
from recovery_git import GitFiles
from test_recovery_operational import bare
from development.spathiphyllum import recovery_hosted as h
from development.spathiphyllum import recovery_consumer as rc

def need(ok,msg):
    if not ok: raise AssertionError(msg)

def reject(fn):
    try: fn()
    except (ValueError,RuntimeError) as e: return type(e).__name__+': '+str(e)
    raise AssertionError('unexpected acceptance')

work,out=map(lambda x:Path(x).resolve(),sys.argv[1:3]);db=work/'db';dg=work/'dg'
PINS=json.loads((Path(__file__).parent/'expected.json').read_text());s=PINS['seed'];c=PINS['consumer'];p=PINS['provider'];expected=PINS['smoke'];assert __debug__
assert sys.version_info[:2]==(3,13)
assert h.read_state is consumer_state and h.validate_snapshot is validate_snapshot
assert Path(h.__file__).resolve()==dg/'development/spathiphyllum/recovery_hosted.py'
assert Path(sys.modules['mc01_prod_milestone'].__file__).resolve()==db/'mc01_prod_milestone.py'
assert not any(k.startswith(('GH_','GITHUB_','RECOVERY_')) and k!='RECOVERY_SEED_FILE' for k in os.environ)
def no_net(*args,**kwargs):raise RuntimeError('network prohibited')
socket.socket.connect=no_net;socket.socket.connect_ex=no_net;socket.create_connection=no_net
os.environ['GIT_ALLOW_PROTOCOL']='file'
root=work/'isolated';root.mkdir()
def mirror(dest,source,commit,ref):
    source=Path(source).resolve();dest=Path(dest).resolve();need(source.is_relative_to(work) and dest.is_relative_to(root),'local peer scope')
    git(dest,'fetch','--depth=1','--no-tags',str(source),commit);git(dest,'update-ref',ref,commit)
    need(git(dest,'rev-parse',ref).decode().strip()==commit,'local ref binding')
def refs(peer,ref,paths,name):return GitFiles(bare(root,name),str(peer),git,ref,paths)
def request(tip,core):return dict(commit=tip,pin=core['snapshot'],authority=core['authority'],standing=core.get('standing',''))

class SyntheticContext:
    def __init__(self,name):
        self.name=name;self.data=bare(root,name+'-data');self.store=bare(root,name+'-store');self.profile=bare(root,name+'-profile');self.n=0;self.previous=None;self.by_label={};self.first_art=None
        mirror(self.data,work/'raw-db',s['commit'],'refs/heads/fixture-seed');mirror(self.profile,work/'profile',s['profile'],'refs/heads/main')
        self.ports={'BeerBelgio/DataBrag':self.data,'BeerBelgio/DiGEST':self.store,'BeerBelgio/BeerBelgio':self.profile};self.reader=refs(self.store,h.RENDER_REF,(h.RECEIPT,h.OUTPUT),name+'-store-reader');self.pr=bare(root,name+'-profile-reader')
    @contextlib.contextmanager
    def workspace(self,locator,token=None,*,metadata_token=None):
        need(locator in self.ports and token in (None,'SYNTHETIC_RENDERER','SYNTHETIC_PUBLISHER') and metadata_token in ('SYNTHETIC_RENDERER','SYNTHETIC_READER'),'local synthetic workspace credential')
        need(token!='SYNTHETIC_PUBLISHER' or locator=='BeerBelgio/BeerBelgio','publisher scope');need(token!='SYNTHETIC_RENDERER' or locator=='BeerBelgio/DiGEST','renderer scope');self.n+=1;yield bare(root,self.name+'-w-'+str(self.n)),str(self.ports[locator]),git
    def call(self,mode,e,at):
        stream=io.StringIO()
        with patch.dict(os.environ,e),patch.object(h,'github_workspace',side_effect=self.workspace),patch.object(h,'now',return_value=at),contextlib.redirect_stdout(stream):h.main(mode)
        return stream.getvalue().strip().splitlines()[-1]
    def environment(self,f,q):
        event=root/(self.name+'-event.json');event.write_text(json.dumps(dict(sender={'id':511},inputs=q)));output=root/(self.name+'-output');output.write_text('')
        e=dict(GITHUB_REPOSITORY='BeerBelgio/DiGEST',GITHUB_REPOSITORY_ID=h.REPOSITORY_ID,GITHUB_REF='refs/heads/main',GITHUB_WORKFLOW_REF=h.WORKFLOW,GITHUB_SHA=c['head'],GITHUB_WORKFLOW_SHA=c['head'],RECOVERY_DG_HEAD=c['head'],GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_RUN_ATTEMPT='1',RECOVERY_MODE='live',RECOVERY_ALLOW_LIVE='yes',RECOVERY_RENDER_SENDER_ID='511',RECOVERY_AUTHORITY_SHA256=q['authority'],RECOVERY_STANDING_ENABLED='yes',RECOVERY_STANDING_B64=f.t.e['RECOVERY_STANDING_B64'],RECOVERY_STANDING_SHA256=q['standing'],GITHUB_EVENT_PATH=str(event),GITHUB_OUTPUT=str(output),GH_TOKEN='SYNTHETIC_RENDERER',RECOVERY_READ_TOKEN='SYNTHETIC_READER')
        return e,output


report={'scope':'HOSTED_PUBLIC_SYNTHETIC_LOCAL_GIT_ONLY','status':'HOLD','publication_authorized':False,'m5_repeated':False,'native_run_identity':'verified separately by workflow and API'}
f=Persistent('test_zero_and_disabled_continuity')
try:
    f.setUp()
    # Same zero fixture used in the accepted pre-release scenario, no release execution.
    f.begin(True);t=f.t
    tip,files=t.s.current();oh,of=t.o.current();core=consumer_state(files);q=request(tip,core)
    need(core['public_head']==oh and of[SNAPSHOT]==files[SNAPSHOT],'storage/output binding')
    need(q['pin']==sha(files[SNAPSHOT])==expected['snapshot_sha256'],'exact accepted synthetic zero snapshot')
    doc=h.validate_snapshot(files[SNAPSHOT],q['pin']);need(doc['metrics']['RELEASES']['value']==22 and doc['metrics']['RELEASES']['mode']=='BASELINE_DELTA' and not core['credits']['RELEASES'],'zero no credit')
    ctx=SyntheticContext('hosted-zero');mirror(ctx.data,t.s.address,tip,h.STORAGE);mirror(ctx.data,t.o.address,oh,'refs/heads/snapshot-output')
    e,output=ctx.environment(f,q);at=t.svc.at
    n=ctx.n;bad=reject(lambda:ctx.call('render',dict(e,RECOVERY_AUTHORITY_SHA256='f'*64),at));need(ctx.n==n and 'authority' in bad,'authority guard before Git')
    need(ctx.call('render',e,at)=='RENDERED','native main render');rh=output.read_text().split('render_head=')[-1].strip();head,stored=ctx.reader.current();need(head==rh,'render head');st,candidate=h.restore(stored);need(st['source']==tip and st['snapshot']==q['pin'] and st['authority']==q['authority'] and st['standing']==q['standing'],'receipt bindings')
    pub=dict(e,GH_TOKEN='SYNTHETIC_PUBLISHER',RECOVERY_RENDER_HEAD=rh);need(ctx.call('publish',pub,at)=='PUBLISHED_SYNTHETIC','local publisher');child,readback=h.profile_version(ctx.pr,str(ctx.profile),git);need(readback==candidate.svg and sha(readback)==st['svg_pin'],'exact SVG readback')
    raw,mapping,display,layout=h.render_production(doc);need(raw==readback,'same-host deterministic SVG');report.update(svg_sha256=sha(raw),snapshot_sha256=q['pin'],display=display,render='RENDERED',publisher='PUBLISHED_SYNTHETIC_LOCAL_ONLY',receipt_pin=st['receipt_pin'])
    need(display==expected['display'],'M5 panel parity');need(json.loads(json.dumps(mapping))==expected['mapping'],'M5 mapping parity');need(json.loads(json.dumps(layout))==expected['layout'],'M5 layout parity');need(sha(raw)==expected['svg_sha256'],'M5 byte parity: cross-platform difference requires review, not renderer redesign')
    need(ctx.call('render',e,at)=='REPLAY' and ctx.call('publish',pub,at)=='SVG_NOOP','replay/noop');need(ctx.reader.current()==(head,stored) and h.profile_version(ctx.pr,str(ctx.profile),git)==(child,readback),'replay refs unchanged')
    accepted={(x['origin'],x['path']):(x['git_blob'],x['sha256']) for x in PINS['import_closure']};imports=[]
    for name,module in sorted(sys.modules.items()):
        path=getattr(module,'__file__',None)
        if not path:continue
        path=Path(path).resolve()
        for origin,base in [('provider',db),('consumer',dg)]:
            if path.is_relative_to(base) and path.suffix=='.py':
                rel=path.relative_to(base).as_posix();native=git(base,'rev-parse','HEAD:'+rel).decode().strip();data=path.read_bytes();actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest();need(actual==native,'import file drift '+rel);need(accepted.get((origin,rel))==(native,sha(data)),'new or changed import vs M5 '+rel);imports.append(dict(module=name,origin=origin,path=rel,git_blob=native,sha256=sha(data)))
    need(any(x['path']=='mc01_prod_milestone.py' for x in imports) and any(x['path']=='mc01_prod_runtime.py' for x in imports),'reader/validator imports')
    report.update(status='PASS_HOSTED_SMOKE',replay='REPLAY',svg_noop='SVG_NOOP',authority_guard='PASS',m5_svg_mapping_layout_parity='PASS',import_subset_count=len(imports),imports=imports)
finally:
    f.doCleanups()
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps(report,sort_keys=True),flush=True)
