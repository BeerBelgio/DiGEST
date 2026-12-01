#!/usr/bin/env python3
"""DiGEST 0.14.0 candidate: frozen 0.13.0 core, flat local F3 application."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORE = ROOT / 'core'
DES = Path.home() / 'Desktop/DES'
BASE_COMMIT = 'fc0e45235d8266ff6e15d93ce3da4d5e43c68db1'
BASE_TREE = '0e9b893472250cf80f7886be591fb6ebf551480f'
BASE_MANIFEST = 'b7c160745cfc34cf8b8fe71e548f14dc21f477e58fdab29250453f40b699c836'
FONT_DIR = Path('runtime/resources/assets/fonts/m-plus-rounded-1c')
FONT_MANIFEST = '2570ea6507db210a0b3505d7648ae1e90e9e6d4f600c64da8d339c39d5d90d44'
PINS = {
    'x86_64': ('3.15.2', {'lxml':'6.2.1','shapely':'2.2.0','fonttools':'4.69.1','brotli':'1.2.1','numpy':'2.5.5'}),
    'arm64': ('3.13.17', {'lxml':'6.1.1','shapely':'2.1.2','fonttools':'4.63.0','brotli':'1.2.0','numpy':'2.3.5'}),
}

def check(ok,msg):
    if not ok: raise ValueError(msg)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def manifest(raw):
    result={}
    for line in raw.decode('utf-8').splitlines():
        h,name=line.split('  ',1);p=Path(name)
        check(re.fullmatch(r'[0-9a-f]{64}',h) and name not in result and not p.is_absolute() and '..' not in p.parts and name==p.as_posix(),'Invalid manifest')
        result[name]=h
    return result

def inventory(folder):
    out={}
    for p in folder.rglob('*'):
        name=p.relative_to(folder).as_posix()
        check(not p.is_symlink(),'Unexpected symlink: '+name)
        if p.is_file():
            if p.name!='.DS_Store':out[name]=sha(p.read_bytes())
        else:check(p.is_dir(),'Unexpected special file: '+name)
    return out

def gitobj(kind,raw): return hashlib.sha1(kind.encode()+b' '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def tree_id(folder,paths):
    def walk(prefix,items):
        files=[];dirs={}
        for path in items:
            first,sep,rest=path.partition('/')
            if sep:dirs.setdefault(first,[]).append(rest)
            else:
                full=prefix+first;mode='100755' if full=='START.command' else '100644';files.append((first,mode,gitobj('blob',(folder/full).read_bytes())))
        for k,children in dirs.items():files.append((k,'40000',walk(prefix+k+'/',children)))
        files.sort(key=lambda t:(t[0]+('/' if t[1]=='40000' else '')).encode())
        return gitobj('tree',b''.join(mode.encode()+b' '+name.encode()+b'\0'+bytes.fromhex(h) for name,mode,h in files))
    return walk('',paths)

def verify_package():
    actual=inventory(ROOT);actual.pop('SHA256SUMS.txt')
    check(actual==manifest((ROOT/'SHA256SUMS.txt').read_bytes()),'F4 package inventory/hash mismatch')
    raw=(CORE/'SHA256SUMS.txt').read_bytes();check(sha(raw)==BASE_MANIFEST,'Core manifest pin mismatch')
    expected=manifest(raw);expected['SHA256SUMS.txt']=BASE_MANIFEST
    check(len(expected)==158 and inventory(CORE)==expected and tree_id(CORE,expected)==BASE_TREE,'Frozen 0.13.0 core mismatch')
    check((ROOT/'START.command').stat().st_mode&0o111 and (CORE/'START.command').stat().st_mode&0o111,'Launcher executable bit missing; chmod +x START.command core/START.command')
    print('F4 PACKAGE PASS',len(actual),flush=True);print('CORE PASS',BASE_TREE,flush=True)
    return expected

def preflight():
    arch=platform.machine();check(sys.platform=='darwin' and arch in PINS,'Native gate requires macOS Intel or Apple Silicon')
    version,expected=PINS[arch]
    check(platform.python_version()==version and sys.prefix!=sys.base_prefix,'Qualified venv required: '+arch+' Python '+version)
    actual={k:importlib.metadata.version(k) for k in expected}
    check(actual==expected,'SVG dependency pin mismatch: '+json.dumps(actual,sort_keys=True))
    import lxml.etree,shapely,fontTools.ttLib,brotli,numpy
    print('NATIVE PREFLIGHT PASS',json.dumps({'python':version,'arch':arch,'macos':platform.mac_ver()[0],'dependencies':actual,'geos':shapely.geos_version_string,'libxml':list(lxml.etree.LIBXML_VERSION)},sort_keys=True),flush=True)

def default_workspace():
    return DES / ('DiGEST-WORKS-F2' if platform.machine()=='x86_64' else 'DiGEST-WORKS-F4')

def workspace(path):
    check(path.is_absolute() and path.is_dir() and not path.is_symlink(),'Existing absolute workspace required: '+str(path))
    w=path.resolve(strict=True)
    check(not (w==ROOT or ROOT in w.parents or w in ROOT.parents),'Workspace must be separate from candidate')
    return w

def font_source(path=None):
    if path is not None:
        check(path.is_absolute() and path.is_dir(),'Explicit font directory unavailable: '+str(path));return path.resolve(strict=True)
    for p in (DES/'DiGEST-FONTS',DES/'DiGEST'/FONT_DIR,DES/'DiGEST_DG-PUB-001_P2B_2026-11-30/DiGEST-P2B-LAB'/FONT_DIR):
        if p.is_dir() and any(p.glob('*.woff2')):return p.resolve(strict=True)
    raise ValueError('Verified font directory not found; set --fonts /absolute/path or recover separately. No automatic download.')

def copy_fonts(stage,source):
    folder=stage/FONT_DIR;raw=(folder/'manifest.json').read_bytes();check(sha(raw)==FONT_MANIFEST,'Font manifest mismatch');m=json.loads(raw);fonts={k:v for k,v in m['files'].items() if k.endswith('.woff2')};check(len(fonts)==7,'Font inventory mismatch')
    for name,info in fonts.items():
        p=source/name;check(p.is_file() and not p.is_symlink(),'Font missing or symlink: '+name);data=p.read_bytes();check(len(data)==info['bytes'] and sha(data)==info['sha256'] and gitobj('blob',data)==info['git_blob'],'Font mismatch: '+name);(folder/name).write_bytes(data)
    print('FONT STAGE PASS 7/7',flush=True)
    return {str((folder/n).relative_to(stage)):info['sha256'] for n,info in fonts.items()}

def install_paths(stage):
    sys.path[:0]=[str(stage),str(stage/'runtime'),str(ROOT/'app'),str(ROOT/'qa'),str(stage/'tests')]

def serve(w,headless):
    import f3_server as f
    import subprocess
    with f.Server(w) as srv:
        print('DiGEST 0.14.0 — LOCAL / STAGING',flush=True)
        print('WORKSPACE:',srv.library.root,flush=True);print('OPEN:',srv.origin,flush=True);print('LIVE:',srv.origin+'/live',flush=True)
        print('Stop: Ctrl+C (unconfirmed drafts are lost)',flush=True)
        if not headless:
            try:
                result=subprocess.run(['/usr/bin/open',srv.origin],timeout=15,check=False)
                if result.returncode:print('Browser not opened; use OPEN address above.',flush=True)
            except (OSError,subprocess.TimeoutExpired):print('Browser not opened; use OPEN address above.',flush=True)
        try:srv.serve_forever()
        except KeyboardInterrupt:print('\nStopped; confirmed archives retained.',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);mode=p.add_mutually_exclusive_group();mode.add_argument('--verify',action='store_true');mode.add_argument('--offline',action='store_true');mode.add_argument('--accept',action='store_true');mode.add_argument('--accept-only',action='store_true');p.add_argument('--workspace',type=Path);p.add_argument('--fonts',type=Path);p.add_argument('--headless',action='store_true');a=p.parse_args()
    expected=verify_package()
    if a.verify:return
    if not a.offline:
        preflight();w=workspace(a.workspace or default_workspace());source=font_source(a.fonts)
    with tempfile.TemporaryDirectory(prefix='digest-014-') as td:
        stage=Path(td)/'core';shutil.copytree(CORE,stage,ignore=shutil.ignore_patterns('.DS_Store'));extra={}
        if not a.offline:extra=copy_fonts(stage,source)
        install_paths(stage)
        try:
            if a.offline:
                import unittest
                suite=unittest.defaultTestLoader.loadTestsFromNames(['test_f1','test_f2','test_f3','test_f4']);result=unittest.TextTestRunner(verbosity=2).run(suite);check(result.wasSuccessful(),'Offline tests failed');print('F4 OFFLINE PASS',result.testsRun,'— Studio37 transport double; native/browser not certified',flush=True)
            else:
                import digest_session as d
                d.verify_runtime()
                if a.accept or a.accept_only:
                    import acceptance
                    acceptance.gate(w,source)
                if not a.accept_only:serve(w,a.headless)
        finally:
            check(inventory(stage)==expected|extra,'Staged core changed');verify_package();print('F4 POSTCHECK PASS — source unchanged',flush=True)

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,RuntimeError,ImportError,importlib.metadata.PackageNotFoundError) as e:
        print('BLOCKED:',e,file=sys.stderr,flush=True);sys.exit(1)
