"""Strict pre-LIVE exporter for the approved Studio 37 botanical renderer.

This module does not publish or modify the legacy Garden. It reuses the
existing public metric quality gate and the existing M PLUS Rounded vector
font conversion source, but applies a NEW explicit SVG allowlist required
for source-derived botanical clip paths and polylines.

No source SVG, history, file path or project identity is copied into output.
"""
from __future__ import annotations

from copy import deepcopy
from enum import Enum
import hashlib
import importlib.util
import math
import re
from pathlib import Path
from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[1]

NS = "http://www.w3.org/2000/svg"
TAG = lambda local: "{" + NS + "}" + local
SCHEMA = "STUDY37_PRELIVE_PUBLIC_SVG_V1"
TITLE = "BeerBelgio Digital EcoSystem — Spathiphyllum Garden"
HEADLINE = "BeerBelgio's Digital EcoSystem — Spathiphyllum"
METRIC_LABELS = ("RELEASES", "COMMITS", "MERGES", "BUILDS",
                 "REVISIONS", "TEST SESSIONS", "PROJECTS", "ACTIVITIES")
TAGS = frozenset(("svg", "g", "defs", "clipPath", "rect", "path",
                  "polyline", "title", "desc", "filter", "feGaussianBlur"))
ATTRS = frozenset(("width", "height", "viewBox", "role", "aria-labelledby",
                   "id", "x", "y", "rx", "ry", "fill", "d", "transform",
                   "opacity", "stroke", "stroke-width", "stroke-linecap",
                   "stroke-linejoin", "stroke-opacity", "points", "clip-path",
                   "clipPathUnits", "display", "font-family",
                   "filter", "filterUnits", "stdDeviation"))
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
PATH = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9eE+.,\s-]+")
COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?")
CLIP_REF = re.compile(r"url\(#([a-zA-Z0-9_.-]+)\)")
FORBIDDEN = (
    b"METRIC-EVENTS", b"metrics-current", b"temporal-events", b"/Users/",
    b"<script", b"<foreignObject", b"PRIVATE", b"NOT LIVE", b"NOT_LIVE",
    b"data-", b"onload=", b"onclick=", b"javascript:", b"https://",
)

def _legacy_vectorizer():
    path = ROOT / "resources/scripts/vectorize-svg-text.py"
    spec = importlib.util.spec_from_file_location("approved_vectorizer", path)
    if spec is None or spec.loader is None:
        raise ValueError("Missing approved font outline engine")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _parse(data: bytes):
    if not isinstance(data, bytes) or len(data) > 6_000_000:
        raise ValueError("Invalid or oversized private SVG")
    if any(fragment in data.upper() for fragment in (b"<!DOCTYPE", b"<!ENTITY")):
        raise ValueError("Entity/DTD declarations forbidden")
    parser = ET.XMLParser(resolve_entities=False, no_network=True,
                          remove_comments=False, strip_cdata=False)
    root = ET.fromstring(data, parser=parser)
    if root.tag != TAG("svg") or len(root.xpath(".//comment()")):
        raise ValueError("Expected comment-free SVG document")
    return root


def _numbers(value):
    if not isinstance(value, str) or not value.strip():
        return False
    return all(NUMBER.fullmatch(t) and math.isfinite(float(t))
               for t in re.split(r"[\s,]+", value.strip()))


def _transform(value):
    arity = {"matrix": (6,), "translate": (1, 2), "scale": (1, 2),
             "rotate": (1, 3), "skewX": (1,), "skewY": (1,)}
    i = 0
    for match in re.finditer(r"(matrix|translate|scale|rotate|skewX|skewY)\(([^()]*)\)", value):
        if value[i:match.start()].strip() or not _numbers(match[2]):
            return False
        if len(re.split(r"[\s,]+", match[2].strip())) not in arity[match[1]]:
            return False
        i = match.end()
    return i > 0 and not value[i:].strip()


def _source_text(root, counts):
    texts = root.xpath(".//*[local-name()='text']")
    expected = []
    for label in METRIC_LABELS:
        expected.extend((label, str(counts[label])))
    actual = ["".join(node.itertext()) for node in texts]
    if actual != expected:
        raise ValueError("Unexpected or stale source text/counters")
    for node in texts:
        if (node.tag != TAG("text") or len(node) or len(node.attrib) > 10
                or (node.tail and node.tail.strip())):
            raise ValueError("Unexpected SVG text content")
    return texts


def _outlined(root, font_loader, *, text_count=16):
    vectorizer = _legacy_vectorizer()
    fonts = font_loader() if font_loader else vectorizer.load_fonts()
    nodes = root.xpath(".//*[local-name()='text']")
    if len(nodes) != text_count:
        raise ValueError("Unexpected counter text inventory before outlining")
    for node in nodes:
        string = node.text
        if not isinstance(string, str) or not string:
            raise ValueError("Empty text cannot be outlined")
        weight = float(node.get("font-weight", "400"))
        nearest = min(vectorizer.WEIGHTS, key=lambda w: abs(w - weight))
        font = fonts[nearest]
        local = deepcopy(node)
        anchor = local.get("text-anchor")
        if anchor not in (None, "end"):
            raise ValueError("Unsupported text anchor")
        if anchor == "end":
            size = float(local.get("font-size", "16"))
            tracking = float(local.get("letter-spacing", "0"))
            cmap = font.getBestCmap()
            metrics = font["hmtx"].metrics
            scale = size / font["head"].unitsPerEm
            width = 0.0
            for glyph in string:
                name = cmap.get(ord(glyph))
                if name is None:
                    raise ValueError("Missing glyph in approved subset")
                width += metrics[name][0]*scale + tracking
            width -= tracking
            local.set("x", str(float(local.get("x", "0"))-width))
        outlined = vectorizer.outlines(font, string, local)
        # Convert standard-library SVG node to lxml before insertion.
        from xml.etree import ElementTree as StdET
        replacement = ET.fromstring(StdET.tostring(outlined, encoding="utf-8"))
        replacement.attrib.pop("aria-label", None)
        for prop in ("opacity",):
            if node.get(prop) is not None:
                replacement.set(prop, node.get(prop))
        parent = node.getparent()
        parent.replace(node, replacement)
    if root.xpath(".//*[local-name()='text']"):
        raise ValueError("Unconverted font text")


def _check_attr(local, value, root, node):
    if local not in ATTRS:
        return False
    if local in ("width", "height", "x", "y", "rx", "ry", "stroke-width"):
        return bool(NUMBER.fullmatch(value)) and math.isfinite(float(value)) and (
            local not in ("width", "height", "rx", "ry", "stroke-width") or float(value) >= 0)
    if local in ("opacity", "stroke-opacity"):
        return bool(NUMBER.fullmatch(value)) and math.isfinite(float(value)) and 0 <= float(value) <= 1
    if local == "viewBox":
        return node is root and value == "0 0 1200 530"
    if local in ("fill", "stroke"):
        return value == "none" or bool(COLOR.fullmatch(value))
    if local == "d":
        return bool(PATH.fullmatch(value)) and len(value) < 180_000
    if local == "transform":
        return _transform(value)
    if local == "points":
        return _numbers(value)
    if local == "role":
        return node is root and value == "img"
    if local == "aria-labelledby":
        return node is root and value == "t desc"
    if local == "stroke-linecap":
        return value in ("round", "butt", "square")
    if local == "stroke-linejoin":
        return value in ("round", "miter", "bevel")
    if local == "clipPathUnits":
        return node.tag == TAG("clipPath") and value in ("userSpaceOnUse", "objectBoundingBox")
    if local == "clip-path":
        return bool(CLIP_REF.fullmatch(value))
    if local == "filter":
        return node.tag == TAG("g") and bool(CLIP_REF.fullmatch(value))
    if local == "filterUnits":
        return node.tag == TAG("filter") and value == "userSpaceOnUse"
    if local == "stdDeviation":
        return (node.tag == TAG("feGaussianBlur") and
                bool(NUMBER.fullmatch(value)) and float(value) == 1.8)
    if local == "display":
        return value == "none"
    if local == "id":
        return bool(re.fullmatch(r"[a-zA-Z][\w.-]*", value))
    # Font markup is disallowed even if present in a source element.
    return False


def _r6_dimensions(root,world):
    # Reuse R6 dimensions guard (exclusive snapshot review extension).
    if not (type(world) is list and len(world)==4 and all(type(v) is int and abs(v)<=20000 for v in world)):
        raise ValueError("Invalid world")
    x,y,r,b=world;w,h=r-x,b-y
    if not (w>0 and h>0 and (root.get('viewBox'),root.get('width'),root.get('height'))==(f'{x} {y} {w} {h}',str(w),str(h))):
        raise ValueError("World/SVG mismatch")
    return x,y,w,h


class _ReviewProfile(Enum):
    SYNTHETIC = "DATABRAG_SYNTHETIC_SNAPSHOT_REVIEW"
    REAL_INFORMATIONAL = "DATABRAG_REAL_INFORMATIONAL_REVIEW"
    PRODUCTION = "REAL_INFORMATIONAL_PRODUCTION_CANDIDATE"


def _sanitize(root, counts, *, private_ids, snapshot_review=False, world=None,
              profile=_ReviewProfile.SYNTHETIC, labels=METRIC_LABELS):
    real_review = profile is _ReviewProfile.REAL_INFORMATIONAL
    production = profile is _ReviewProfile.PRODUCTION
    if profile is not _ReviewProfile.SYNTHETIC and not (real_review or production):
        raise ValueError("Unknown internal review profile")
    if (real_review or production) and (not snapshot_review or world is None):
        raise ValueError("Real review requires Centric snapshot dimensions")
    if world is not None:
        if not snapshot_review:
            raise ValueError("Dynamic dimensions restricted to snapshot review")
        _r6_dimensions(root,world)
    elif (root.get("viewBox"), root.get("width"), root.get("height")) != (
        "0 0 1200 530", "1200", "530"):
        raise ValueError("Invalid source Garden dimensions")
    lifecycle, source = (("FC08_STATELESS_NEUTRAL/1", profile.value)
                         if snapshot_review else
                         ("STUDY37_STATUS_MATURITY_INDEPENDENT_GROWTH_V1_PROPOSED",
                          "PRIVATE_STATUS_AND_PARTIAL_DOCUMENTED_EVIDENCE_NOT_LIVE"))
    if root.get("data-lifecycle-contract") != lifecycle:
        raise ValueError("Unexpected Garden renderer provenance")
    if root.get("data-source-contract") != source:
        raise ValueError("Unknown private renderer input contract")
    if root.xpath(".//*[local-name()='text']"):
        raise ValueError("Unconverted source text not publishable")
    if any(ET.QName(n).localname not in TAGS for n in root.iter()):
        raise ValueError("Forbidden SVG node or namespace")
    clip_ids = {}
    for node in root.iter(TAG("clipPath")):
        old = node.get("id")
        if not old or old in clip_ids:
            raise ValueError("Missing or duplicate clip ID")
        clip_ids[old] = f"c{len(clip_ids)}"
    if len(clip_ids) < 2:
        raise ValueError("Missing botanical clipping")
    # Only the renderer's bounded, constant-strength Gaussian filters may
    # cross the private-to-public boundary. IDs are remapped, never exposed.
    filter_ids = {}
    for node in root.iter(TAG("filter")):
        old = node.get("id")
        if (not old or not re.fullmatch(r"study37-variegation-blur-[0-9]+", old)
                or old in filter_ids or old in clip_ids
                or node.getparent() is None or node.getparent().tag != TAG("defs")
                or set(node.attrib) != {"id", "filterUnits", "x", "y", "width", "height"}
                or node.get("filterUnits") != "userSpaceOnUse"
                or len(node) != 1 or node[0].tag != TAG("feGaussianBlur")
                or dict(node[0].attrib) != {"stdDeviation": "1.8"}):
            raise ValueError("Unapproved collaborative spathe blur definition")
        coords = (node.get("x"), node.get("y"), node.get("width"), node.get("height"))
        if (not all(NUMBER.fullmatch(v or "") and math.isfinite(float(v)) for v in coords)
                or not (-1200 < float(coords[0]) < 1200)
                or not (-1200 < float(coords[1]) < 1200)
                or not (0 < float(coords[2]) < 1200)
                or not (0 < float(coords[3]) < 1200)):
            raise ValueError("Unbounded collaborative spathe filter")
        filter_ids[old] = f"f{len(filter_ids)}"
    if any(node.getparent() is None or node.getparent().tag != TAG("filter")
           for node in root.iter(TAG("feGaussianBlur"))):
        raise ValueError("Unexpected Gaussian filter location")
    clean = ET.Element(TAG("svg"), nsmap={None: NS}, width=root.get("width"),
                       height=root.get("height"), viewBox=root.get("viewBox"), role="img",
                       attrib={"aria-labelledby": "t desc"})
    ET.SubElement(clean, TAG("title"), id="t").text = (
        "Spatophillium Snapshot - real informational snapshot" if production else
        "Spatophillium Snapshot - real informational review - non-live" if real_review else
        ("Spatophillium Snapshot - synthetic review" if world is not None else "Spathiphyllum Snapshot - synthetic review") if snapshot_review else TITLE)
    if production:
        desc = ("Spatophillium Snapshot; real informational snapshot; " +
                "; ".join(f"{label}: {counts[label]}" for label in labels) +
                ". F = frozen baseline; N/A = unavailable. Neutral procedural morphology, not observed age.")
    elif real_review:
        desc = ("Spatophillium Snapshot; real informational review; non-live; " +
                "; ".join(f"{label}: {counts[label]}" for label in labels) +
                ". F = frozen baseline; N/A = unavailable. Neutral procedural morphology, not observed age.")
    elif snapshot_review:
        desc = (("Spatophillium" if world is not None else "Spathiphyllum") + " Snapshot; synthetic review; " +
                "; ".join(f"{label}: {counts[label]}" for label in labels) +
                ". F = frozen baseline; N/A = unavailable. Neutral procedural morphology, not observed age.")
    else:
        desc = ("Spathiphyllum Garden; " +
                "; ".join(f"{label}: {counts[label]}" for label in labels) +
                ". Builds includes successful Pages deployments and documented local device builds. "
                "Revisions and test sessions are documented verified minima.")
    ET.SubElement(clean, TAG("desc"), id="desc").text = desc

    def copy_element(src, dest):
        if not isinstance(src.tag, str) or src.tag not in {TAG(n) for n in TAGS - {"svg", "title", "desc"}}:
            raise ValueError("Unsupported nested SVG element")
        dst = ET.SubElement(dest, src.tag)
        for attr, value in src.attrib.items():
            if not isinstance(value, str) or attr.startswith("{") or ":" in attr:
                raise ValueError("Unapproved SVG namespace/attribute")
            if attr.startswith("data-") or attr in ("aria-label", "font-family"):
                continue
            if attr == "id":
                if src.tag == TAG("clipPath"):
                    if value not in clip_ids:
                        raise ValueError("Unrecognized clip ID")
                    dst.set("id", clip_ids[value])
                elif src.tag == TAG("filter"):
                    if value not in filter_ids:
                        raise ValueError("Unrecognized blur filter ID")
                    dst.set("id", filter_ids[value])
                continue  # All other internal IDs are removed.
            if attr in ("clip-path", "filter"):
                match = CLIP_REF.fullmatch(value)
                targets = clip_ids if attr == "clip-path" else filter_ids
                if not match or match[1] not in targets:
                    raise ValueError("Missing internal SVG reference")
                value = f"url(#{targets[match[1]]})"
            if not _check_attr(attr, value, clean, dst):
                raise ValueError(f"Unapproved SVG attribute: {attr}")
            dst.set(attr, value)
        if src.text and src.text.strip():
            raise ValueError("Unapproved visible text in artwork")
        for child in src:
            copy_element(child, dst)
            if child.tail and child.tail.strip():
                raise ValueError("Unapproved SVG tail text")

    for child in root:
        copy_element(child, clean)
    ids = {el.get("id") for el in clean.iter() if el.get("id")}
    if len(ids) != 2+len(clip_ids)+len(filter_ids):
        raise ValueError("Nonunique SVG IDs")
    for el in clean.iter():
        for attribute in ("clip-path", "filter"):
            ref = el.get(attribute)
            if ref and (not CLIP_REF.fullmatch(ref) or
                        CLIP_REF.fullmatch(ref)[1] not in ids):
                raise ValueError("Broken internal SVG reference")
    minimum_paths = 100 if snapshot_review else 1500
    if len(clean.xpath(".//*[local-name()='path']")) < minimum_paths:
        raise ValueError("Native geometry or outlines absent")
    data = ET.tostring(clean, encoding="utf-8", xml_declaration=True) + b"\n"
    if len(data) > (6_000_000 if world is not None else 4_000_000) or any(x in data for x in FORBIDDEN):
        raise ValueError("Oversized or unsafe public candidate")
    # No project slug, private event registry, or source metadata may escape.
    if any(name.encode("utf-8") in data for name in private_ids):
        raise ValueError("Project name leaked to public SVG")
    reread = _parse(data)
    if world is not None:
        _r6_dimensions(reread,world)
    if len(reread.findall(TAG("title"))) != 1 or len(reread.findall(TAG("desc"))) != 1:
        raise ValueError("Malformed accessible SVG")
    return data


def export_public_svg(private_bytes: bytes, counts: dict[str,int], *, private_ids, font_loader=None) -> bytes:
    if not isinstance(counts, dict) or tuple(counts) != METRIC_LABELS:
        raise ValueError("Use existing DES eight-counter quality gate first")
    if any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("Counter values must be verified nonnegative integers")
    root = _parse(private_bytes)
    # Shared Studio37 scene already contains exactly the sixteen counters.
    _source_text(root, counts)
    _outlined(root, font_loader)
    return _sanitize(root, counts, private_ids=private_ids)


SNAPSHOT_FOOTER = "SNAPSHOT / SYNTHETIC / F = FROZEN"
CENTRIC_FOOTER = "Spatophillium / SNAPSHOT / F = FROZEN"
REAL_REVIEW_FOOTER = "Spatophillium / REVIEW / F = FROZEN"


def export_snapshot_svg(private_bytes, display, *, private_ids, font_loader=None, world=None):
    """Separate synthetic snapshot boundary; original integer gate unchanged."""
    return _export_snapshot_svg(private_bytes, display, private_ids=private_ids,
                                font_loader=font_loader, world=world,
                                profile=_ReviewProfile.SYNTHETIC)


def export_real_review_svg(private_bytes, display, *, private_ids, font_loader=None, world):
    """Explicit local real-information review; never publication authority."""
    return _export_snapshot_svg(private_bytes, display, private_ids=private_ids,
                                font_loader=font_loader, world=world,
                                profile=_ReviewProfile.REAL_INFORMATIONAL)


PATRIMONY_LABELS = ("RELEASES", "COMMITS", "MERGES", "SOURCE FILES", "LOC", "DOCS", "PROJECTS", "ACTIVITIES")


def panel_label(key):
    """Expand the public caption without renaming the metric in data or receipts."""
    return "LINES OF CODE" if key == "LOC" else key


def export_patrimony_review_svg(private_bytes, display, *, private_ids, font_loader=None, world):
    """Only non-live real review; no production profile/authority."""
    return _export_snapshot_svg(private_bytes, display, private_ids=private_ids,
                                font_loader=font_loader, world=world,
                                profile=_ReviewProfile.REAL_INFORMATIONAL, labels=PATRIMONY_LABELS)


def _export_snapshot_svg(private_bytes, display, *, private_ids, font_loader, world, profile, labels=METRIC_LABELS):
    if labels != METRIC_LABELS and (labels != PATRIMONY_LABELS or profile not in (_ReviewProfile.REAL_INFORMATIONAL, _ReviewProfile.PRODUCTION)):
        raise ValueError("Invalid Patrimony export profile")
    if not isinstance(display, dict) or tuple(display) != labels:
        raise ValueError("Snapshot panel inventory")
    for key, value in display.items():
        pattern = r"(?:N/A|[0-9]{1,16}(?: F)?)"
        if labels == PATRIMONY_LABELS and key == "LOC":
            pattern = r"(?:0|[1-9][0-9]{0,2}|[1-9][0-9]{0,12}\.[0-9]K)"
        if type(value) is not str or not re.fullmatch(pattern, value):
            raise ValueError("Snapshot panel display")
    root = _parse(private_bytes)
    nodes = root.xpath(".//*[local-name()='text']")
    public = {panel_label(k): display[k] for k in labels}
    expected = [v for pair in public.items() for v in pair] + [REAL_REVIEW_FOOTER if profile is _ReviewProfile.REAL_INFORMATIONAL else CENTRIC_FOOTER if world is not None else SNAPSHOT_FOOTER]
    if [n.text for n in nodes] != expected or any(n.tag != TAG("text") or len(n) for n in nodes):
        raise ValueError("Snapshot panel content mismatch")
    _outlined(root, font_loader, text_count=17)
    return _sanitize(root, public, private_ids=private_ids, snapshot_review=True,
                     world=world, profile=profile, labels=tuple(public))


def _index_path(node):
    out = []
    while node.getparent() is not None:
        parent = node.getparent()
        out.append(parent.index(node))
        node = parent
    return list(reversed(out))


def _at(root, path):
    for i in path:
        root = root[i]
    return root


def _equivalence(review, production, footer_path):
    """Compare entire sanitized trees, normalizing exactly three bound nodes."""
    a, b = _parse(review), _parse(production)
    if (a[0].tag != TAG("title") or b[0].tag != TAG("title") or
            a[1].tag != TAG("desc") or b[1].tag != TAG("desc")):
        raise ValueError("Metadata position mismatch")
    x, y = _at(a, footer_path), _at(b, footer_path)
    if (footer_path[0] < 2 or x.tag != TAG("g") or y.tag != TAG("g") or
            x.attrib != y.attrib or not len(x) or not len(y) or
            any(z.tag != TAG("path") for z in list(x)+list(y)) or
            ET.tostring(x, method="c14n") == ET.tostring(y, method="c14n")):
        raise ValueError("Unexpected outlined footer delta")
    # Only the two metadata texts may differ; all their attributes/tails remain.
    b[0].text = a[0].text
    b[1].text = a[1].text
    y.getparent().replace(y, deepcopy(x))
    aa, bb = ET.tostring(a, method="c14n"), ET.tostring(b, method="c14n")
    if aa != bb:
        raise ValueError("Unauthorized structural difference")
    return {"review_svg_sha256": hashlib.sha256(review).hexdigest(),
            "production_svg_sha256": hashlib.sha256(production).hexdigest(),
            "normalized_sha256": hashlib.sha256(aa).hexdigest(),
            "footer_path": footer_path, "allowed": ["title", "description", "outlined_footer"]}


def export_production_pair(private_bytes, display, *, private_ids, font_loader=None, world, labels=METRIC_LABELS):
    """Use one native scene; both outlines pass the same strict exporter."""
    root = _parse(private_bytes)
    nodes = root.xpath(".//*[local-name()='text']")
    if len(nodes) != 17 or nodes[-1].text != CENTRIC_FOOTER:
        raise ValueError("Production footer inventory")
    # _outlined replaces one text by one group in place; _sanitize prepends
    # precisely title and desc and otherwise preserves child order.
    path = _index_path(nodes[-1])
    path[0] += 2
    production = _export_snapshot_svg(private_bytes, display, private_ids=private_ids,
                                      font_loader=font_loader, world=world,
                                      profile=_ReviewProfile.PRODUCTION, labels=labels)
    root.set("data-source-contract", _ReviewProfile.REAL_INFORMATIONAL.value)
    nodes[-1].text = REAL_REVIEW_FOOTER
    review = _export_snapshot_svg(ET.tostring(root, encoding="utf-8"), display,
                                    profile=_ReviewProfile.REAL_INFORMATIONAL, labels=labels,
                                    private_ids=private_ids, font_loader=font_loader, world=world)
    proof = _equivalence(review, production, path)
    if labels == PATRIMONY_LABELS:
        # First qualify the original strict production/review pair. Then remove
        # only the already-validated diagnostic group, from the active public
        # Patrimony rendering. The historical/legacy export remains unchanged.
        a, b = _parse(review), _parse(production)
        for tree in (a, b):
            footer = _at(tree, path)
            footer.getparent().remove(footer)
        production = ET.tostring(b, encoding="utf-8", xml_declaration=True) + b"\n"
        b[0].text = a[0].text
        b[1].text = a[1].text
        aa, bb = ET.tostring(a, method="c14n"), ET.tostring(b, method="c14n")
        if aa != bb:
            raise ValueError("Unauthorized footer removal difference")
        proof.update(production_svg_sha256=hashlib.sha256(production).hexdigest(),
                     normalized_sha256=hashlib.sha256(aa).hexdigest(),
                     allowed=["title", "description", "outlined_footer_removed"])
    return production, proof
