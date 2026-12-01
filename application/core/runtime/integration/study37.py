"""Studio 37: proposal for independent maturity, vegetative volume and flowering.

Private-only, non-LIVE extension of the approved Study 36 renderer.
Project status determines adulthood; documented evidence changes the canopy;
attributable releases/milestones supply additional flowering cycles.
No event absence is interpreted as evidence of youth.
"""
from __future__ import annotations

from copy import deepcopy
from math import exp, isfinite
from pathlib import Path
import re

from lxml import etree as ET

from engine.renderer import render
from engine.parameters import Style
from engine.botanical import primitives as core, stems
ROOT = Path(__file__).resolve().parents[1]

POLICY = "STUDY37_STATUS_MATURITY_INDEPENDENT_GROWTH_V1_PROPOSED"
STATUS = "STUDY37_PRIVATE_LAB_PROPOSAL_NOT_LIVE"
SCHEMA = "0.1.0"
PHASE_MATURITY = {
    "FINAL": 1.0,
    "PENDING": .83,
    "CANDIDATE": .67,
    "STAGING": .42,
    "UNVERIFIED": .25,
}
MAX_EXTRA_LEAVES = 3
MAX_EXTRA_FLOWERS = 2
FLOWER_LIFT = 16.0  # Studio37 only; scene units before maturation/clone transforms.
# Deterministic per-flower palette; bloom index 0 is the original flower.
MIXED_SPATHE_COLORS = ("#83B7AC", "#CEA5B5", "#9DA8D2", "#CDB68F")
# Documented-events saturation only affects biomass; never maturity.
def biomass_for(n: int) -> float:
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("Invalid documented evidence")
    return round(1.0 - exp(-n / 14.0), 6)






def proposed_state(origins: dict, evidence: dict, previous: dict | None = None, *, phases: dict) -> dict:
    """Immutable project->pid mapping, monotone growth, strict previous checkpoint."""
    if set(origins) != set(evidence) or len(set(origins.values())) != len(origins):
        raise ValueError("Project evidence or identities incomplete")
    if set(phases) != set(origins) or any(v not in PHASE_MATURITY for v in phases.values()):
        raise ValueError("Incomplete local phase input")
    past = {}
    if previous is not None:
        if (not isinstance(previous, dict) or previous.get("schema_version") != SCHEMA
                or previous.get("policy") != POLICY or previous.get("status") != STATUS
                or not isinstance(previous.get("projects"), dict)
                or set(previous["projects"]) != set(origins)):
            raise ValueError("Incompatible study37 checkpoint: explicit migration required")
        past = previous["projects"]
    states = {}
    for slug, pid in sorted(origins.items(), key=lambda v: v[1]):
        status = {"phase": phases[slug], "maturity": PHASE_MATURITY[phases[slug]]}
        e = evidence[slug]
        n = e["observed"]
        cycles = e["cycles"]
        if (not isinstance(n, int) or isinstance(n, bool) or n < 0
                or not isinstance(cycles, int) or isinstance(cycles, bool)
                or cycles < 0 or cycles > n):
            raise ValueError("Inconsistent project evidence")
        before = past.get(slug)
        if before is not None:
            if (not isinstance(before, dict) or before.get("pid") != pid
                    or before.get("phase") not in PHASE_MATURITY
                    or any(not isinstance(before.get(k), (int, float))
                           or isinstance(before.get(k), bool)
                           or not isfinite(before[k])
                           for k in ("maturity", "biomass"))
                    or not 0 <= before["maturity"] <= 1
                    or not 0 <= before["biomass"] <= 1
                    or any(not isinstance(before.get(k), int)
                           or isinstance(before.get(k), bool) or before[k] < 0
                           for k in ("evidence_peak", "cycle_peak"))):
                raise ValueError("Invalid previous study37 plant checkpoint")
        biomass = max(before["biomass"] if before else 0, biomass_for(n))
        maturity = max(before["maturity"] if before else 0, status["maturity"])
        state = {
            "pid": pid,
            "phase": status["phase"],
            "maturity": round(maturity, 6),
            "biomass": round(biomass, 6),
            "evidence_peak": max(n, before["evidence_peak"] if before else 0),
            "cycle_peak": max(cycles, before["cycle_peak"] if before else 0),
        }
        # The biological stage never regresses even when a project enters a new
        # STAGING/CANDIDATE cycle after its first FINAL release.
        states[slug] = state
    return {"schema_version": SCHEMA, "policy": POLICY, "status": STATUS,
            "project_data_quality": "STATUS_VERIFIED_EVIDENCE_PARTIAL__NOT_AGE",
            "projects": states}


def _rotate_about(p, degrees):
    return (f"translate({core.fmt(p.x)} {core.fmt(p.y)}) "
            f"rotate({core.fmt(degrees)}) "
            f"translate({core.fmt(-p.x)} {core.fmt(-p.y)})")


def _find_one(root, expression, **kwargs):
    items = root.xpath(expression, **kwargs)
    if len(items) != 1:
        raise ValueError(f"Missing/duplicate botanical component: {expression}")
    return items[0]


def _clone(source, parent, nucleus, angle, copy_id, tag):
    el = deepcopy(source)
    for child in el.iter():
        if child.get("id") is not None:
            del child.attrib["id"]
        # Do not mutate original source or live graph.
        child.set("data-study37-copy", f"{tag}-{copy_id}")
    el.attrib.pop("display", None)
    el.attrib.pop("opacity", None)
    previous = el.get("transform")
    el.set("transform", _rotate_about(nucleus, angle) + (" " + previous if previous else ""))
    parent.append(el)
    return el


def _mixed_spathe_color(pid: int, bloom_index: int) -> str:
    """One stable chromatic identity per bloom, distinct for adjacent clones."""
    return MIXED_SPATHE_COLORS[(pid + bloom_index) % len(MIXED_SPATHE_COLORS)]


def _recolor_mixed_spathe(group, p, bloom_index: int):
    """Color only the four existing stripes in this specific flower copy."""
    clipped = [node for node in group if node.get("clip-path")]
    if len(clipped) != 1 or len(clipped[0]) != 1:
        raise ValueError("Missing or duplicate collaborative spathe overlay")
    filtered = clipped[0][0]
    if not filtered.get("filter"):
        raise ValueError("Collaborative flower blur layer missing")
    bands = list(filtered)
    if len(bands) != 4 or any(node.tag != core.NS + "path" for node in bands):
        raise ValueError("Unexpected collaborative spathe color geometry")
    color = _mixed_spathe_color(p.pid, bloom_index)
    for band in bands:
        if band.get("fill") not in MIXED_SPATHE_COLORS:
            raise ValueError("Unknown collaborative spathe pigment")
        band.set("fill", color)


def _add_mixed_spathe_veins(group, p, root):
    """Variegated, *lateral* spathe lamina; keep central orange spadix intact.

    A single global clip definition follows the procedural spathe outline.
    All clones reference that definition in their own local flower coordinates,
    so bands cannot extend beyond the lamina or turn into extra pistils.
    """
    v = p.vigor()
    length = (40 + 30 * v) * (.85 + .2 * core.rand("flowerH", p.pid))
    width = length * (.32 + .09 * core.rand("flowerW", p.pid))
    source = group.find(core.NS + "path")
    if source is None or not source.get("d"):
        raise ValueError("Missing procedural spathe lamina for variegation")
    defs = root.find(core.NS + "defs")
    if defs is None:
        defs = ET.Element(core.NS + "defs")
        root.insert(0, defs)
    clip_id = f"study37-variegated-lamina-{p.pid}"
    if root.xpath('.//*[@id=$clip]', clip=clip_id):
        raise ValueError("Duplicate botanical lamina clip")
    clip = ET.SubElement(defs, core.NS + "clipPath", id=clip_id,
                         clipPathUnits="userSpaceOnUse")
    ET.SubElement(clip, core.NS + "path", d=source.get("d"))
    blur_id = f"study37-variegation-blur-{p.pid}"
    if root.xpath('.//*[@id=$blur]', blur=blur_id):
        raise ValueError("Duplicate collaborative variegation blur filter")
    # User-space bounds contain the entire soft fringe without relying on
    # browser-specific default filter margins; outer clip contains the result.
    blur = ET.SubElement(defs, core.NS + "filter", id=blur_id,
                         filterUnits="userSpaceOnUse",
                         x=core.fmt(-2 * width),
                         y=core.fmt(-length - 10),
                         width=core.fmt(4 * width),
                         height=core.fmt(length + 20))
    ET.SubElement(blur, core.NS + "feGaussianBlur", stdDeviation="1.8")
    wash = ET.Element(core.NS + "g", attrib={"clip-path": f"url(#{clip_id})"})
    color_layer = ET.SubElement(wash, core.NS + "g",
                                attrib={"filter": f"url(#{blur_id})"})
    # Outer clipping occurs after the blur, including for rotated clones.
    # Four soft bands of ONE pigment per bloom, no grey/multicolor stacking.
    # The original exact-outline clip protects all clones.
    bands = (
        (("M", (-.39, -.25)), ("C", (-.57, -.43), (-.47, -.62), (-.12, -.83)),
         ("C", (-.28, -.58), (-.22, -.40), (-.22, -.25)), ("Z",)),
        (("M", (-.53, -.35)), ("C", (-.59, -.45), (-.40, -.61), (-.12, -.72)),
         ("C", (-.31, -.53), (-.36, -.41), (-.40, -.31)), ("Z",)),
        (("M", (.22, -.26)), ("C", (.43, -.41), (.47, -.64), (.09, -.83)),
         ("C", (.23, -.59), (.23, -.40), (.12, -.27)), ("Z",)),
        (("M", (.42, -.35)), ("C", (.56, -.46), (.38, -.62), (.10, -.72)),
         ("C", (.29, -.52), (.34, -.41), (.32, -.32)), ("Z",)),
    )
    color = _mixed_spathe_color(p.pid, 0)
    for segments in bands:
        tokens = []
        for seg in segments:
            tokens.append(seg[0])
            for pair in seg[1:]:
                tokens.extend((core.fmt(pair[0] * width),
                               core.fmt(pair[1] * length)))
        ET.SubElement(color_layer, core.NS + "path", d=" ".join(tokens),
                      fill=color, opacity=".5")
    # Above the ivory lamina, UNDER the existing central vein/spadix.
    group.insert(1, wash)


def enrich_study36(result: dict, state: dict, origins: dict, mixed_projects=None) -> dict:
    """Only add deterministic copies and scaling to an in-memory Study 36 tree.

    Extra leaves duplicate an *entire anchored lamina+petiole pair* under one
    rotation about the same nucleus. Extra flowers duplicate a peduncle+spathe
    pair under one rotation, so source attachments remain consistent.
    """
    if state.get("policy") != POLICY or state.get("status") != STATUS:
        raise ValueError("Only private proposed Study37 state may be rendered")
    if mixed_projects is None:
        mixed_projects = {slug: False for slug in origins}
    if (not isinstance(mixed_projects, dict) or set(mixed_projects) != set(origins)
            or any(type(value) is not bool for value in mixed_projects.values())):
        raise ValueError("Unreviewed mixed collaboration signal or project mismatch")
    root = result["root"]
    plant_by_id = {p.pid: p for p in result["plants"]}
    if set(origins.values()) != set(plant_by_id):
        raise ValueError("Plant identity set changed")
    report = {}
    for slug, pid in sorted(origins.items(), key=lambda t:t[1]):
        p = plant_by_id[pid]
        s = state["projects"][slug]
        if s["pid"] != pid:
            raise ValueError("Misassigned plant state")
        m, b = s["maturity"], s["biomass"]
        if m < .8:
            # A young plant can be leafy without changing age classification.
            # Existing Study36 leaf activation stays mature-stage dependent.
            leaf_extra = min(2, round(b * 2))
        else:
            leaf_extra = min(MAX_EXTRA_LEAVES, round(b * MAX_EXTRA_LEAVES))
        leaf_orig = result["visible_leaves"][pid]
        # A mature but minimally documented project is an ADULT, SMALL plant.
        # Keep 3 leaves plus one flower, add existing leaves and new ones as
        # verified activity accumulates. The source Study36 scene is unaltered.
        if m >= .8:
            leaf_count = min(leaf_orig, 3 + round(2 * b))
            for idx in range(leaf_count, leaf_orig):
                for el in root.xpath('.//*[@data-origin=$pid and (@data-leaf=$key or @data-leaf-attachment=$key)]',
                                     pid=str(pid), key=f'n20-leaf-{pid}-{idx}'):
                    el.set("display", "none")
        visible_base = min(leaf_orig, 3 + round(2*b)) if m >= .8 else leaf_orig
        # The copies reuse existing clip definitions only; no new IDs or masks.
        if b > 0 and leaf_extra:
            source_idx = min(visible_base - 1, 1)
            source_key = f"n20-leaf-{pid}-{source_idx}"
            leaf = _find_one(root, './/*[@data-leaf=$key and @data-origin=$pid]',
                             key=source_key, pid=str(pid))
            stalk = _find_one(root, './/*[@data-leaf-attachment=$key and @data-origin=$pid]',
                              key=source_key, pid=str(pid))
            for idx in range(leaf_extra):
                rotation = ((-1) ** idx) * (11 + 10 * (idx // 2)) + 4 * (idx % 2)
                _clone(leaf, leaf.getparent(), p, rotation, idx, f"leaf-{pid}")
                _clone(stalk, stalk.getparent(), p, rotation, idx, f"petiole-{pid}")
        # Mature plants retain their adult morphology, irrespective of work_state.
        # Higher biomass enriches roots and canopy very gently within bounded space.
        fullness = .88 + .12 * b if m >= .8 else .96 + .04 * b
        for el in root.xpath('.//*[@data-origin=$pid]', pid=str(pid)):
            if el.get("data-study37-copy") or any(a.get("data-study37-copy") for a in el.iterancestors()):
                continue
            if any(a.get("data-origin") == str(pid) for a in el.iterancestors()):
                continue
            if abs(fullness - 1) > 1e-8:
                prior = el.get("transform")
                scale = (f"translate({core.fmt(p.x)} {core.fmt(p.y)}) "
                         f"scale({core.fmt(fullness)}) "
                         f"translate({core.fmt(-p.x)} {core.fmt(-p.y)})")
                el.set("transform", scale + (" " + prior if prior else ""))
        # Only a verified project-scoped collaboration enables qualitative
        # veins. The existing flower count and mature morphology stay intact.
        if m >= .80 and mixed_projects[slug]:
            spathes = root.xpath(
                './/*[@data-origin=$pid and @data-flower and local-name()="g"]',
                pid=str(pid))
            if len(spathes) != 1:
                raise ValueError("Expected exactly one source spathe for mixed project")
            _add_mixed_spathe_veins(spathes[0], p, root)
        flowers = 0
        if m >= .80:
            flowers = min(MAX_EXTRA_FLOWERS, s["cycle_peak"])
            # Copy only from the complete existing mature flower source.
            for source_type in ("spathe", "peduncle"):
                elements = root.xpath('.//*[@data-origin=$pid and @data-flower]', pid=str(pid))
                sources = [
                    el for el in elements
                    if ((ET.QName(el).localname == "g") == (source_type == "spathe"))
                    and (ET.QName(el).localname in ("g", "path"))
                ]
                if len(sources) != 1:
                    raise ValueError(f"Expected single {source_type} for {slug}")
                src = sources[0]
                for idx in range(flowers):
                    rotation = (-1 if idx%2 else 1) * (12 + (idx//2)*13 + min(12, max(0, s['cycle_peak'] - 2) * 2))
                    copy = _clone(src, src.getparent(), p, rotation, idx, f"flower-{pid}-{source_type}")
                    if source_type == "spathe" and mixed_projects[slug]:
                        _recolor_mixed_spathe(copy, p, idx + 1)
        report[slug] = {"pid": pid, "stage": "adult" if m >= .80 else "young",
                        "maturity": m, "biomass": b,
                        "visible_base_leaves": visible_base,
                        "extra_leaves": leaf_extra,
                        "extra_flowers": flowers,
                        "mixed_flower_signal": bool(m >= .80 and mixed_projects[slug])}
    root.set("data-art-study", "37-independent-maturity-volume-flowering")
    root.set("data-lifecycle-contract", POLICY)
    root.set("data-source-contract", "PRIVATE_STATUS_AND_PARTIAL_DOCUMENTED_EVIDENCE_NOT_LIVE")
    root.set("aria-label", "PRIVATE LAB Study 37: real DES counters; project stage and proposed independent vegetative/flowering cycles; NOT LIVE")
    for text in root.xpath('.//*[local-name()="text"]'):
        if text.text:
            text.text = text.text.replace("STUDY 36 /", "STUDY 37 /").replace("36 / N=", "37 / N=")
    result["study37_report"] = report
    result["svg_bytes"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return result


def _lift_flower_sources(result):
    """Raise each original spathe and lengthen its attached peduncle.

    Work in the original scene coordinates before Studio37 copies. The shared
    maturation transform stays in place; each copy inherits the same anchored
    pair. Do not scale the spathe or alter leaves, roots, water or counters.
    """
    root = result["root"]
    for flower in result["records"]["flowers"]:
        key = flower["flower"]
        spathe = _find_one(root, './/*[local-name()="g" and @data-flower=$key]', key=key)
        ped = _find_one(root, './/*[local-name()="path" and @data-flower=$key]', key=key)
        x, y = flower["tip"]
        ax, ay = flower["peduncle_anchor"]
        curves = flower["peduncle_cubics"]
        if (ay <= y or curves[0][0] != (ax, ay) or curves[-1][-1] != (x, y)
                or ped.get("d") != stems.path_multi(curves)):
            raise ValueError("Unexpected Studio37 peduncle source geometry")
        prior = spathe.get("transform", "")
        token = f"translate({core.fmt(x)} {core.fmt(y)})"
        pos = prior.rfind(token)
        if pos < 0 or not prior[pos + len(token):].startswith(" rotate("):
            raise ValueError("Unexpected Studio37 spathe attachment transform")
        new_y = y - FLOWER_LIFT
        replacement = f"translate({core.fmt(x)} {core.fmt(new_y)})"
        spathe.set("transform", prior[:pos] + replacement + prior[pos + len(token):])
        factor = (ay - new_y) / (ay - y)
        extended = tuple(tuple((px, ay + (py - ay) * factor)
                               for px, py in curve) for curve in curves)
        # Preserve the original anchor and the precise new attachment.
        extended = (( (ax, ay), *extended[0][1:]), *extended[1:])
        extended = (*extended[:-1], (*extended[-1][:-1], (x, new_y)))
        ped.set("d", stems.path_multi(extended))
        ped.set("data-peduncle-end", f"{core.fmt(x)},{core.fmt(new_y)}")
        flower["tip"] = (x, new_y)
        flower["peduncle_cubics"] = extended
        flower["visual_top"] -= FLOWER_LIFT
        flower["above_own_leaves_by"] += FLOWER_LIFT


def render_study37(counts, origins, state, *, mixed_projects=None):
    from hashlib import sha256
    import json
    style = Style.from_dict(json.loads((ROOT/"input/styles/study-35.json").read_text()))
    maturity = {v["pid"]: v["maturity"] for v in state["projects"].values()}
    base = render(counts["PROJECTS"], style, counts=counts, maturity=maturity)
    _lift_flower_sources(base)
    out = enrich_study36(base, state, origins, mixed_projects=mixed_projects)
    root = out["root"]
    texts = root.xpath('.//*[local-name()="text"]')
    n = counts["PROJECTS"]
    expected = ["BeerBelgio's Digital EcoSystem — Spathiphyllum"]
    for label in ("RELEASES", "COMMITS", "MERGES", "BUILDS", "REVISIONS",
                  "TEST SESSIONS", "PROJECTS", "ACTIVITIES"):
        expected.extend((label, str(counts[label])))
    expected.extend((f"STUDY 37 / {n} PROJECTS FIXTURE / NOT LIVE", f"37 / N={n}"))
    if [t.text for t in texts] != expected:
        raise ValueError("Unexpected Studio37 display text contract")
    for node in [texts[0], *texts[-2:]]:
        node.getparent().remove(node)
    out["svg_bytes"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    out["svg_sha256"] = sha256(out["svg_bytes"]).hexdigest()
    return out


