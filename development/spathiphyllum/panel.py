"""Narrow panel-only candidate for the original 1200x530 outlined layout.

Pure transformation of captured bytes; no botanical renderer, writer, or
publication authority. Unsupported layouts and mixed/filter SVG fail closed.
The trusted caller supplies the reviewed archive/artifact bindings separately.
"""
from dataclasses import dataclass
import importlib.util
import math
from pathlib import Path
import re
from xml.etree import ElementTree as StdET

from . import preserved as P

ORDER = ('RELEASES', 'COMMITS', 'MERGES', 'BUILDS', 'REVISIONS',
         'TEST SESSIONS', 'PROJECTS', 'ACTIVITIES')
CHANGED = frozenset(('RELEASES', 'COMMITS', 'MERGES', 'BUILDS'))
NS = 'http://www.w3.org/2000/svg'
TAG = lambda n: '{' + NS + '}' + n
MAX = 4 << 20
VECTOR = 'runtime/resources/scripts/vectorize-svg-text.py'
MANIFEST = 'runtime/resources/assets/fonts/m-plus-rounded-1c/manifest.json'
EXPORT = 'runtime/integration/study37_export.py'
PINS = {VECTOR: '989f2f4c5a93499a1146c93cfa875eedf8ad4fe91ae41f319f395bdc18055c1b',
        MANIFEST: '2570ea6507db210a0b3505d7648ae1e90e9e6d4f600c64da8d339c39d5d90d44',
        EXPORT: '05255001d7b493b652824e26807486ee944dfa752f0390981c9fca9d0562931a'}


@dataclass(frozen=True)
class Result:
    svg: bytes
    source_sha256: str
    artifact_sha256: str
    nonpanel_sha256: str
    changed: tuple[str, ...]
    # Union of actual glyph bounds for old/new value, in original user units.
    regions: tuple[tuple[float, float, float, float], ...]
    publication_authorized: bool = False


def _load(core):
    core = Path(core).resolve(strict=True)
    for name, digest in PINS.items():
        path = core / name
        P.need(path.resolve(strict=True) == path and P.sha(path.read_bytes()) == digest,
               'SOURCE_PIN')
    def module(name, relative):
        spec = importlib.util.spec_from_file_location(name, core / relative)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    vector = module('_fc_vector', VECTOR)
    return vector, module('_fc_export', EXPORT), vector.load_fonts()


def _xml():
    from lxml import etree as ET
    return ET


def _canon(node):
    return _xml().tostring(node, method='c14n', with_comments=False)


def _parse(raw, approved):
    ET = _xml()
    P.need(type(raw) is bytes and 0 < len(raw) <= MAX, 'SVG_SIZE')
    P.need(b'\x00' not in raw and not raw.startswith(b'\xef\xbb\xbf'), 'SVG_ENCODING')
    raw.decode('utf-8', errors='strict')
    # Reject DTD, entities, PI (except the ordinary UTF-8 declaration), comments.
    body = re.sub(br'^<\?xml version=[\"\']1\.0[\"\'] encoding=[\"\'](?:UTF-8|utf-8)[\"\']\?>', b'', raw, count=1)
    P.need(not any(x in body for x in (b'<!', b'<?')), 'SVG_MARKUP')
    root = ET.fromstring(raw, parser=ET.XMLParser(resolve_entities=False, no_network=True, encoding='utf-8'))
    P.need(root.tag == TAG('svg') and root.getprevious() is None and root.getnext() is None,
           'SVG_ROOT')
    P.need((root.get('width'), root.get('height'), root.get('viewBox')) ==
           ('1200', '530', '0 0 1200 530'), 'SVG_WORLD')
    ids, refs = set(), []
    allowed = {TAG(n) for n in ('svg', 'g', 'defs', 'clipPath', 'rect', 'path', 'polyline')}
    for node in root.iter():
        P.need(node.tag in allowed and (node.tag != TAG('svg') or node is root), 'SVG_ELEMENT')
        P.need(set(node.nsmap.values()) <= {NS}, 'SVG_NAMESPACE')
        P.need(not (node.text or '').strip() and not (node.tail or '').strip(), 'SVG_TEXT')
        for k, v in node.attrib.items():
            # Keep only the nonmixed R6-style passive subset, no metadata/links.
            if k == 'id':
                P.need(node.tag == TAG('clipPath') and node.getparent().tag == TAG('defs')
                       and v not in ids, 'SVG_ID')
                ids.add(v)
            if k == 'clip-path':
                P.need(not any(a.tag in (TAG('defs'), TAG('clipPath')) for a in node.iterancestors())
                       and node.tag not in (TAG('defs'), TAG('clipPath')), 'SVG_REF')
                match = approved.CLIP_REF.fullmatch(v)
                P.need(match is not None, 'SVG_REF')
                refs.append(match[1])
            P.need(k not in ('aria-labelledby', 'filter', 'filterUnits', 'stdDeviation', 'font-family')
                   and approved._check_attr(k, v, root, node), 'SVG_ATTR')
    P.need(set(refs) <= ids, 'SVG_REF')
    return root


def _spec(i, value):
    # Exact coordinates/style from public composition.TEXT_ITEMS[2:-2].
    x = ('39', '166')[(i // 2) % 2]
    row = i // 4
    y = (('129', '202', '276', '365'), ('163', '236', '310', '404'))[i % 2][row]
    size, weight, tracking = ('34.4', '800', '-.8') if i % 2 else ('10.6', '700', '1.12')
    return StdET.Element(TAG('text'), {'x': x, 'y': y, 'font-size': size,
        'font-weight': weight, 'letter-spacing': tracking}), str(value), int(weight)


def _group(vector, fonts, i, value):
    node, text, weight = _spec(i, value)
    group = vector.outlines(fonts[weight], text, node)
    group.attrib.pop('aria-label')
    group.attrib.pop('data-font')
    return _xml().fromstring(StdET.tostring(group, encoding='utf-8'))


def _bounds(group):
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path
    bounds = []
    for node in group:
        m = re.fullmatch(r'translate\(([-.0-9]+) ([-.0-9]+)\) scale\(([-.0-9]+) ([-.0-9]+)\)', node.get('transform', ''))
        P.need(m is not None, 'GLYPH_TRANSFORM')
        x, y, sx, sy = map(float, m.groups())
        pen = BoundsPen(None)
        parse_path(node.get('d'), TransformPen(pen, (sx, 0, 0, sy, x, y)))
        if pen.bounds:
            bounds.append(pen.bounds)
    P.need(bool(bounds), 'GLYPH_BOUNDS')
    return _union(bounds)


def _union(boxes):
    return tuple((min if i < 2 else max)(b[i] for b in boxes) for i in range(4))


def _slot(i, bounds):
    node, _, _ = _spec(i, '')
    x, y = float(node.get('x')), float(node.get('y'))
    # Conservative cells in the historical panel, disjoint from other labels.
    P.need(all(math.isfinite(v) for v in bounds) and x - 2 <= bounds[0]
           and bounds[2] <= (164 if x == 39 else 360)
           and y - (33 if i % 2 else 11) <= bounds[1] and bounds[3] <= y + 3,
           'PANEL_OVERFLOW')


def transform(raw, *, expected, history, candidates, core):
    P.hex_digest(expected)
    P.need(type(raw) is bytes and P.sha(raw) == expected, 'SOURCE_BINDING')
    P.values(history)
    P.values(candidates)
    P.need(history['PROJECTS'] == 9 and candidates['PROJECTS'] == 9
           and {k for k in ORDER if history[k] != candidates[k]} == CHANGED, 'COUNTER_SCOPE')
    vector, approved, fonts = _load(core)
    root = _parse(raw, approved)
    old = [_group(vector, fonts, i, label if i % 2 == 0 else history[label])
           for i, label in enumerate(k for k in ORDER for _ in range(2))]
    # Exact canonical comparison, no heuristic text search or generated raw scene.
    keys = [_canon(n) for n in old]
    groups = [(g, _canon(g)) for g in root.iter(TAG('g'))
              if len(g) and all(n.tag == TAG('path') for n in g)]
    matches = [[g for g, canonical in groups if canonical == key] for key in keys]
    P.need(all(len(m) == 1 for m in matches), 'PANEL_AMBIGUOUS_OR_MISSING')
    nodes = [m[0] for m in matches]
    parent = nodes[0].getparent()
    P.need(parent is not None and parent.tag == TAG('g') and all(n.getparent() is parent for n in nodes), 'PANEL_PARENT')
    P.need(list(parent) == nodes, 'PANEL_ORDER')
    # No inherited transforms, opacity or clip in the panel itself. Outer frame
    # may clip the original world; it is preserved rather than rewritten.
    P.need(set(parent.attrib) <= {'fill'}, 'PANEL_STYLE')
    for ancestor in parent.iterancestors():
        P.need(set(ancestor.attrib) <= ({'width', 'height', 'viewBox', 'role'} if ancestor is root else {'clip-path', 'fill'}), 'PANEL_ANCESTOR')
    for i, node in enumerate(old):
        _slot(i, _bounds(node))
    regions = []
    for i, label in enumerate(ORDER):
        j = i * 2 + 1
        if label not in CHANGED:
            continue
        replacement = _group(vector, fonts, j, candidates[label])
        b = _bounds(replacement)
        _slot(j, b)
        regions.append(_union((_bounds(old[j]), b)))
        parent.replace(nodes[j], replacement)
    output = _xml().tostring(root, encoding='utf-8', xml_declaration=True) + b'\n'
    after = _parse(output, approved)
    # Remove precisely the four changed values in copies; compare entire tree.
    before = _parse(raw, approved)
    for doc in (before, after):
        for i, label in enumerate(ORDER):
            if label in CHANGED:
                key = _canon(old[i*2+1] if doc is before else _group(vector, fonts, i*2+1, candidates[label]))
                matches = [g for g in doc.iter(TAG('g')) if len(g)
                           and all(n.tag == TAG('path') for n in g) and _canon(g) == key]
                P.need(len(matches) == 1, 'POSTCHECK_PANEL')
                matches[0].getparent().remove(matches[0])
    nonpanel = _canon(before)
    P.need(nonpanel == _canon(after), 'NONPANEL_DRIFT')
    return Result(output, expected, P.sha(output), P.sha(nonpanel),
                  tuple(k for k in ORDER if k in CHANGED), tuple(regions))
