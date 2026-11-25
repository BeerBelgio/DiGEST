"""Local Studio 37 pilot. No DES lookup; only explicit synthetic input."""
import argparse, json
from pathlib import Path
from contract import validate,strict_load,read_bundle,bundle_bytes,commit,digest

def generate(doc,previous=None):
    from integration.study37 import proposed_state,render_study37
    from integration.study37_export import export_public_svg
    counts,origins,evidence,phases,mixed=validate(doc)
    state=proposed_state(origins,evidence,previous,phases=phases)
    scene=render_study37(counts,origins,state,mixed_projects=mixed)
    raw=scene['svg_bytes'];svg=export_public_svg(raw,counts,private_ids=tuple(origins))
    report={'schema':'studio37-standalone-lab/0.1','counts':counts,'nuclei':8,'approved_art_study':37,'source_svg_sha256':digest(raw),'mixed_flower_projects':sum(mixed[k] and state['projects'][k]['maturity']>=.8 for k in origins),'publication_authorized':False}
    return bundle_bytes(svg,state,report)
def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    for cmd in ('render','replay'):
        q=s.add_parser(cmd);q.add_argument('input',type=Path);q.add_argument('bundle',type=Path)
        if cmd=='render': q.add_argument('--bootstrap',action='store_true')
    q=s.add_parser('restore');q.add_argument('checkpoint',type=Path);q.add_argument('bundle',type=Path)
    a=p.parse_args()
    if a.command=='restore':
        data=a.checkpoint.read_bytes();read_bundle(data);changed=commit(a.bundle,data)
    else:
        doc=strict_load(a.input.read_bytes());validate(doc)
        exists=a.bundle.exists()
        if not exists and (a.command!='render' or not a.bootstrap): raise ValueError('Missing checkpoint; bootstrap must be explicit')
        if exists and getattr(a,'bootstrap',False): raise ValueError('Refusing bootstrap over existing checkpoint')
        previous=read_bundle(a.bundle.read_bytes())[1] if exists else None
        data=generate(doc,previous)
        if a.command=='replay' and data!=a.bundle.read_bytes(): raise ValueError('Replay diverged; output unchanged')
        changed=commit(a.bundle,data)
    print(json.dumps({'changed':changed,'bundle_sha256':digest(data)}))
if __name__=='__main__':main()
