"""Stable CLI/API for a stand-alone, private, non-LIVE Spathiphyllum renderer.

No prior SVG is read. No DES data, GitHub APIs, collectors or workflows are used.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from lxml import etree as ET
from .pipeline import stage32
from .parameters import Style, DEFAULT
from .maturation import apply_maturation
from .botanical.primitives import root_nodes
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = (1, 5, 8, 12)
LABELS = ('RELEASES', 'COMMITS', 'MERGES', 'BUILDS', 'REVISIONS',
          'TEST SESSIONS', 'PROJECTS', 'ACTIVITIES')


def read_fixture(path: Path, n: int) -> dict[str, int]:
    doc = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(doc, dict) or set(doc) != {'fixture', 'nuclei', 'counts'} or doc['fixture'] != 'SYNTHETIC_NOT_LIVE' or doc['nuclei'] != n:
        raise ValueError('Invalid, missing or mismatched fixture metadata')
    metrics = doc['counts']
    if not isinstance(metrics, dict) or set(metrics) != set(LABELS):
        raise ValueError('Unapproved or missing fixture labels')
    for key, value in metrics.items():
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError('Invalid fixture count: '+key)
    if metrics['PROJECTS'] != n:
        raise ValueError('Projects count differs from botanical nucleus count')
    return metrics


def render(n: int, style: Style = DEFAULT, counts: dict | None = None, *, maturity: dict | None = None):
    if n not in SCENARIOS:
        raise ValueError(f'Unsupported fixture: {n}; choose from {SCENARIOS}')
    style.validate()
    if counts is None:
        counts = read_fixture(ROOT/'input'/'fixtures'/f'n{n:02}.json', n)
    else:
        if not isinstance(counts, dict) or set(counts) != set(LABELS) or counts['PROJECTS'] != n:
            raise ValueError('Invalid direct fixture')
        if any(not isinstance(v,int) or isinstance(v,bool) or v < 0 for v in counts.values()):
            raise ValueError('Direct fixture counts must be verified nonnegative integers')
    # Study 36 starts from adult-capable morphology even for synthetic shoots.
    # Never change baseline Studio 35 when maturity was not requested.
    plants_override = ([replace(p, age=max(9., p.age)) for p in root_nodes(n)]
                       if maturity is not None else None)
    result = stage32(n, style, counts, plants_override=plants_override)
    root = result['root']
    root.set('data-lab-version', 'studio32-code-only-0.1.0')
    root.set('data-source-contract', 'SYNTHETIC_NOT_LIVE')
    study35 = style.juvenile_petiole_bias > 0
    if any((style.petiole_shortening, style.petiole_straightening,
            style.lamina_turn, style.secondary_root_flow, style.juvenile_petiole_bias)):
        if study35:
            root.set('data-art-study','35-juvenile-petiole-stratification')
            root.set('aria-label',root.get('aria-label','').replace('Study 32', 'Study 35'))
            for node in root.xpath('.//*[local-name()="text"]'):
                if node.text:
                    node.text=node.text.replace('STUDY 32 /','STUDY 35 /').replace('32 / N=','35 / N=')
        else:
            root.set('data-art-study','34-compact-petioles-organic-secondary-roots')
            root.set('aria-label',root.get('aria-label','').replace('Study 32', 'Study 34'))
            for node in root.xpath('.//*[local-name()="text"]'):
                if node.text:
                    node.text=node.text.replace('STUDY 32 /','STUDY 34 /').replace('32 / N=','34 / N=')
    if style != DEFAULT:
        root.set('data-art-style', 'custom-isolated-fixture')
    if maturity is not None:
        apply_maturation(result, maturity)
    data = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    result.update(svg_bytes=data, svg_sha256=hashlib.sha256(data).hexdigest())
    return result


def write_if_changed(path: Path, data: bytes) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return False
    path.write_bytes(data)
    return True


def main():
    ap = argparse.ArgumentParser(description='Render isolated Spathiphyllum, never publishes.')
    ap.add_argument('--scenario', type=int, choices=SCENARIOS, default=8)
    styles = ap.add_mutually_exclusive_group()
    styles.add_argument('--style', type=Path, help='Optional JSON parameter overrides')
    styles.add_argument('--baseline', action='store_true', help='Use frozen Studio 32 parameters instead of the Study 34 preview preset')
    ap.add_argument('--fixture', type=Path, help='Optional synthetic test fixture JSON')
    growth = ap.add_mutually_exclusive_group()
    growth.add_argument('--maturity', type=float, help='Synthetic uniform maturity 0..1, NOT project age')
    growth.add_argument('--maturity-map', type=Path, help='JSON mapping of ALL synthetic nucleus IDs to maturity 0..1')
    ap.add_argument('--output', type=Path, help='SVG destination; defaults to root preview.svg only for n08')
    ap.add_argument('--png', type=Path, help='Optional PNG render for local visual QA')
    ap.add_argument('--report', type=Path, help='Optional private QA JSON')
    args = ap.parse_args()
    if args.output is None:
        if args.scenario != 8:
            ap.error('--output is required for scenarios other than n08 to protect the reviewed root preview.svg')
        args.output = ROOT/'preview.svg'
    # API remains Studio 32 baseline; CLI preview defaults to isolated Study 35.
    # Study 33D and Study 34 can be reproduced with the corresponding style JSON.
    candidate = ROOT / 'input/styles/study-35.json'
    style = (DEFAULT if args.baseline else
             Style.from_dict(json.loads((args.style or candidate).read_text(encoding='utf-8'))))
    counts = read_fixture(args.fixture, args.scenario) if args.fixture else None
    maturity = None
    if args.maturity is not None:
        maturity = {p.pid: args.maturity for p in root_nodes(args.scenario)}
    elif args.maturity_map is not None:
        obj = json.loads(args.maturity_map.read_text(encoding='utf-8'))
        if not isinstance(obj, dict) or any(not isinstance(k, str) or not k.isdecimal() for k in obj):
            ap.error('Maturity map must be an object with integer-string nucleus IDs')
        maturity = {int(k): v for k,v in obj.items()}
    r = render(args.scenario, style, counts, maturity=maturity)
    status = 'updated' if write_if_changed(args.output,r['svg_bytes']) else 'unchanged'
    if args.png:
        import cairosvg
        png = cairosvg.svg2png(bytestring=r['svg_bytes'])
        write_if_changed(args.png, png)
    if args.report:
        report = {
            'status':'ISOLATED / SYNTHETIC / NOT LIVE',
            'nuclei':args.scenario,
            'leaves':len(r['records']['leaves']),
            'flowers':len(r['records']['flowers']),
            'roots':len(r['records']['roots']),
            'fine_rootlets':len(r['rootlets']),
            'mature_roots_adjusted':len(r['mature_ids']),
            'thick_secondary_roots_reshaped':len(r['reshaped_secondaries']),
            'svg_sha256':r['svg_sha256'],
            'style':style.__dict__,
            'maturity_stages':r.get('maturity_stages'),
            'visible_leaves':r.get('visible_leaves'),
            'limitations':['Art review pending','Temporal mapping not integrated',
                           'Public sanitizer and GitHub deployment not tested'],
        }
        write_if_changed(args.report,(json.dumps(report,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps({'svg':str(args.output),'write':status,'sha256':r['svg_sha256'],'scenario':args.scenario,'bytes':len(r['svg_bytes'])},sort_keys=True))


if __name__ == '__main__':
    main()
