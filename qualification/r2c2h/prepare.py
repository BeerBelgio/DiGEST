#!/usr/bin/env python3
import hashlib,json,os,pathlib,subprocess,sys,urllib.request
P=pathlib.Path
root=P(sys.argv[1]).resolve();here=P(__file__).parent
p=json.loads((here/'expected.json').read_text())
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(d,*args):return subprocess.check_output(['git','-C',str(d),*args])
def rev(d,s='HEAD'):return git(d,'rev-parse',s).decode().strip()
def parent(d):
    return [l.split()[1].decode() for l in git(d,'cat-file','commit','HEAD').split(b'\n\n',1)[0].splitlines() if l.startswith(b'parent ')]
def fonts(dg):
    d=dg/'runtime/resources/assets/fonts/m-plus-rounded-1c';m=read(d/'manifest.json')
    need((m['source_repository'],m['source_commit'],m['source_path'])==('BeerBelgio/beerbelgio.github.io','a2a6a2d7c5c3f94375ee62a907effc1a64e171bd','assets/fonts/m-plus-rounded-1c'),'font source pin')
    names={'m-plus-rounded-1c-latin-'+str(w)+'-normal.woff2' for w in (100,300,400,500,700,800,900)}|{'OFL.txt'};need(set(m['files'])==names,'font inventory')
    for n,i in m['files'].items():
        p=d/n
        if p.exists():b=p.read_bytes()
        else:
            need(n!='OFL.txt','OFL missing');url='https://raw.githubusercontent.com/'+m['source_repository']+'/'+m['source_commit']+'/'+m['source_path']+'/'+n
            with urllib.request.urlopen(url,timeout=30) as r:b=r.read(i['bytes']+1)
        need(len(b)==i['bytes'] and sha(b)==i['sha256'] and blob(b)==i['git_blob'],'font binding '+n)
        if not p.exists():p.write_bytes(b)
    print('7/7 font binaries + OFL PASS',flush=True)

db=root/'db';dg=root/'dg';raw=root/'raw-db';profile=root/'profile'
for key,d in [('provider',db),('consumer',dg)]:
    a=p[key];need(rev(d)==a['head'] and rev(d,'HEAD^{tree}')==a['tree'] and parent(d)==[a['parent']],key+' exact source binding')
need(rev(raw)==p['seed']['commit'] and rev(profile)==p['seed']['profile'],'public seeds exact head')
# Every provider manifest entry must be exact, and coverage must equal tracked files other than the manifest itself.
seen=set()
for row in (db/'SHA256SUMS.txt').read_text().splitlines():
    digest,name=row.split(maxsplit=1);name=name.lstrip('*').removeprefix('./');f=(db/name).resolve();need(db.resolve() in f.parents and f.is_file() and name not in seen,'manifest path');need(sha(f.read_bytes())==digest,'provider file '+name);seen.add(name)
tracked=set(git(db,'ls-files','-z').decode().rstrip('\0').split('\0'))
need(len(seen)==144 and seen==tracked-{'SHA256SUMS.txt'},'provider manifest coverage')
need(sha((db/'.github/workflows/recovery-intake.yml').read_bytes())==p['provider']['intake_sha256'],'intake workflow pin')
need(sha((db/'.github/workflows/mc01-controlled-publish.yml').read_bytes())==p['provider']['publisher_sha256'],'publisher workflow pin')
need(blob((dg/'development/spathiphyllum/recovery_hosted.py').read_bytes())==p['consumer']['new_blob'],'consumer blob')
seed=git(raw,'show','HEAD:snapshots/current.json');need(sha(seed)==p['seed']['snapshot_sha256'],'FC08 seed pin');(root/'seed.json').write_bytes(seed)
need(sha(git(profile,'show','HEAD:assets/development-garden.svg'))==p['seed']['profile_svg_sha256'],'profile seed pin')
fonts(dg)
print('EXACT CHECKOUT / 144 PROVIDER MANIFEST / WORKFLOW PINS / PUBLIC SEEDS / FONTS PASS',flush=True)
