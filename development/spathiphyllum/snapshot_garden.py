"""FC08 A: synthetic snapshot -> existing native botanical geometry -> outlined SVG.
No acquisition, history, botanical checkpoint or publication.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

from operational_snapshot import decode, semantic
from memory import instant

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
sys.path.insert(0, str(RUNTIME))
from engine.pipeline import stage32
from engine.parameters import Style
from engine.botanical.primitives import Plant
from integration.study37 import _lift_flower_sources, _add_mixed_spathe_veins
from integration import study37_export as E
from lxml import etree as ET

from .shared_snapshot import PROVIDER_COMMIT, FIXTURE_PIN, LABELS, sha
from . import centric_geometry as C

POLICY = "FC08_STATELESS_NEUTRAL/1"
MAX_NUCLEI = 12  # bounded review capacity, not a catalog rule
NEUTRAL_SHAPE = 9.0  # internal geometry parameter, NOT an observed age


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode()


def identity(project_id):
    # Stable seed in this distinct artwork namespace, not a historical PID.
    return int.from_bytes(hashlib.sha256(
        ("fc08-snapshot/" + project_id).encode()).digest()[:6], "big")


def layout(projects):
    n = len(projects)
    if not 1 <= n <= MAX_NUCLEI:
        raise ValueError("Outside qualified snapshot layout capacity")
    rows = sorted(projects, key=lambda p: p["id"])
    seeds = [identity(p["id"]) for p in rows]
    if len(set(seeds)) != n:
        raise ValueError("Identity collision")
    # Even spacing within original garden; reflow is permitted in stateless A.
    span = min(600, (n-1)*110)
    return [(row, Plant(seed, 805-span/2+span*i/max(1,n-1),
                        352 + (seed % 7)-3, NEUTRAL_SHAPE))
            for i,(row,seed) in enumerate(zip(rows,seeds))]


def panel(doc):
    return {k: ("N/A" if doc["metrics"][k]["value"] is None else
                str(doc["metrics"][k]["value"]) +
                (" F" if doc["metrics"][k]["mode"] == "BASELINE_ONLY" else ""))
            for k in LABELS}


def render_doc(doc, *, centric=True):
    return _render_doc(doc, centric=centric, profile=E._ReviewProfile.SYNTHETIC)


def _render_doc(doc, *, centric=True, profile, patrimony_display=None):
    if patrimony_display is not None and (profile not in (E._ReviewProfile.REAL_INFORMATIONAL, E._ReviewProfile.PRODUCTION) or tuple(patrimony_display) != E.PATRIMONY_LABELS):
        raise ValueError("Patrimony profile or panel mismatch")
    if profile in (E._ReviewProfile.REAL_INFORMATIONAL, E._ReviewProfile.PRODUCTION):
        accepted_policies = ("FC08-INFORMATIONAL/1",)
        if profile is E._ReviewProfile.PRODUCTION or patrimony_display is not None:
            accepted_policies += ("DES-RECOVERY/1",)
        if not centric or doc["synthetic"] is not False or doc["policy"] not in accepted_policies:
            raise ValueError("Real review profile mismatch")
    elif profile is not E._ReviewProfile.SYNTHETIC or doc["synthetic"] is not True:
        raise ValueError("Synthetic review profile mismatch")
    pairs = layout(doc["projects"])
    if centric:
        pairs = [(row, Plant(p.pid, 805, p.y, p.age)) for row,p in pairs]
    display = panel(doc)
    counts = {k: doc["metrics"][k]["value"] for k in LABELS}
    style = Style.from_dict(json.loads((RUNTIME/"input/styles/study-35.json").read_text()))
    # Existing stage32 has an explicit plants_override seam; no fixture spoofing.
    scene = stage32(len(pairs), style, counts, plants_override=[p for _,p in pairs])
    root = scene["root"]
    _lift_flower_sources(scene)
    seeds = {p.pid for _,p in pairs}
    if {r["pid"] for r in scene["records"]["leaves"]} != seeds or {r["pid"] for r in scene["records"]["flowers"]} != seeds:
        raise ValueError("Botanical origin inventory")
    # R4 Portable accepts no blur effects. Plan the unvariegated native
    # geometry first; the qualified spathe wash is applied after translation.
    evidence = None
    positions = {p.pid:(p.x,p.y) for _,p in pairs}
    if centric:
        slots = {p.pid:i for i,(_,p) in enumerate(pairs)}
        # Local planner ordinals only; geometric IDs and seeds stay unchanged.
        for el in root.xpath('.//*[@data-origin]'):
            el.set("data-origin", str(slots[int(el.get("data-origin"))]))
        source = C.serial(root)
        anchors = {i:(p.x,p.y) for i,(_,p) in enumerate(pairs)}
        templates = C.templates(root,anchors)
        dxs,pos,log = C.plan(templates)
        world = C.extents(templates,len(pairs),log)
        C.validate_bounds(templates,dxs,len(pairs),world)
        expanded = C.compose(source,len(pairs),dxs,world)
        C.check_geometry(source,expanded,len(pairs),dxs)
        root = C.xml(expanded)
        # Portable mask is an occupancy approximation, not raster acceptance.
        measured = C.metrics(expanded,len(pairs))
        initial_areas = C.metrics(source,len(pairs))["areas_px"]
        template_areas = [int(templates[i]["mask"].sum()) for i in range(len(pairs))]
        # Integer translations on a 2px grid preserve canopy area and reject
        # clipping by the expanded frame. Water clipping is intentional.
        if measured["areas_px"] != initial_areas:
            raise ValueError(f"Canopy clipping or compression: {initial_areas} -> {measured['areas_px']}")
        reverse = {i:p.pid for i,(_,p) in enumerate(pairs)}
        for el in root.xpath('.//*[@data-origin]'):
            el.set("data-origin",str(reverse[int(el.get("data-origin"))]))
        positions = {reverse[i]:pos[i] for i in pos}
        evidence = {"world":list(world),"scale":1,"policy":C.POLICY,
                    "genesis":"single centre; sorted stable IDs, not chronology",
                    "placement":log,"canopy_areas_before":initial_areas,
                    "unclipped_template_canopy_areas":template_areas,
                    "geometry_translation_only":True,"occupancy":measured}
    for row,p in pairs:
        flowers = root.xpath('.//*[local-name()="g" and @data-origin=$pid and @data-flower]', pid=str(p.pid))
        if len(flowers) != 1:
            raise ValueError("Expected one native flower per snapshot nucleus")
        if row["collaboration"] is True:
            _add_mixed_spathe_veins(flowers[0], p, root)

    texts = root.xpath('.//*[local-name()="text"]')
    expected = ["BeerBelgio's Digital EcoSystem — Spathiphyllum"]
    for k in LABELS:
        expected.extend((k,str(counts[k])))
    n = len(pairs)
    expected += [f"STUDY 32 / {n} PROJECTS FIXTURE / NOT LIVE", f"32 / N={n}"]
    if [t.text for t in texts] != expected:
        raise ValueError("Unexpected native panel inventory")
    texts[0].getparent().remove(texts[0])
    texts[-1].getparent().remove(texts[-1])
    texts[-2].text = (E.REAL_REVIEW_FOOTER if profile is E._ReviewProfile.REAL_INFORMATIONAL
                      else E.CENTRIC_FOOTER if centric else E.SNAPSHOT_FOOTER)
    fonts = E._legacy_vectorizer().load_fonts()
    # Fit the exact full integer (no rounding/truncation) to the existing columns.
    for i,k in enumerate(LABELS):
        node = texts[2+i*2]
        node.text = display[k]
        font = fonts[800]
        units = sum(font["hmtx"].metrics[font.getBestCmap()[ord(c)]][0] for c in node.text)
        size = min(float(node.get("font-size")), 112 * font["head"].unitsPerEm / units)
        node.set("font-size", str(size))
        node.set("letter-spacing", "0")
    if patrimony_display is not None:
        display = patrimony_display
        # Give the claim its own gap without shifting the last row into the waterline.
        claims = root.xpath('.//*[local-name()="g" and starts-with(@aria-label, "FUN IS A SERIOUS THING")]')
        if len(claims) != 1 or not claims[0].get("transform"):
            raise ValueError("Unexpected Garden claim")
        claim = claims[0]
        claim.set("transform", "translate(0 10) " + claim.get("transform"))
        # Reclaim the former title band. Keep row four below the waterline
        # (y=352) and above the wordmark. The protected plant field starts at x=370.
        for i, k in enumerate(E.PATRIMONY_LABELS):
            row, column = divmod(i, 2)
            baseline = 72 + 100 * row
            for node, value, y, size in ((texts[1+i*2], E.panel_label(k), baseline, 18),
                                         (texts[2+i*2], display[k], baseline + 38, 39)):
                node.set("x", str((39, 195)[column]))
                node.set("y", str(y))
                node.text = value
                font = fonts[min(fonts, key=lambda w: abs(w-float(node.get("font-weight","400"))))]
                units = sum(font["hmtx"].metrics[font.getBestCmap()[ord(c)]][0] for c in value)
                # Fit long values independently of the legacy panel's glyph sizes.
                node.set("font-size", str(min(size, 136 * font["head"].unitsPerEm / units)))
                node.set("letter-spacing","0")
    root.set("data-lifecycle-contract", POLICY)
    root.set("data-source-contract", profile.value)
    exporter = (E.export_real_review_svg if profile is E._ReviewProfile.REAL_INFORMATIONAL
                else E.export_snapshot_svg)
    export_args = dict(private_ids=tuple(row["id"] for row,_ in pairs),
                       font_loader=lambda: fonts,
                       world=evidence["world"] if centric else None)
    if patrimony_display is not None and profile is E._ReviewProfile.REAL_INFORMATIONAL:
        svg = E.export_patrimony_review_svg(ET.tostring(root, encoding="utf-8"), display, **export_args)
    elif profile is E._ReviewProfile.PRODUCTION:
        if patrimony_display is not None:
            export_args["labels"] = E.PATRIMONY_LABELS
        svg, proof = E.export_production_pair(ET.tostring(root, encoding="utf-8"), display,
                                              **export_args)
        evidence["profile_equivalence"] = proof
    else:
        svg = exporter(ET.tostring(root, encoding="utf-8"), display, **export_args)
    mapping = [{"id":row["id"], "seed":p.pid, "position":list(positions[p.pid]),
                "project_state":row["state"], "collaboration":row["collaboration"],
                "variegation":row["collaboration"] is True,
                "observed":None, "cycles":None, "maturity":None}
               for row,p in pairs]
    return svg, mapping, display, evidence


@dataclass(frozen=True)
class Candidate:
    snapshot: bytes
    svg: bytes
    receipt: bytes

    @property
    def pin(self):
        return sha(canonical([sha(self.snapshot),sha(self.svg),sha(self.receipt)]))


def prepare(raw, *, expected, source_commit, last_good=None, previous_pin=None):
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("Exact source commit required")
    doc = decode(raw, expected)
    if last_good is None:
        if previous_pin is not None:
            raise ValueError("Missing last-good")
    else:
        if not isinstance(last_good,Candidate) or last_good.pin != previous_pin:
            raise ValueError("Last-good binding")
        prior = json.loads(last_good.receipt)
        if prior["svg_sha256"] != sha(last_good.svg) or prior["snapshot_sha256"] != sha(last_good.snapshot):
            raise ValueError("Last-good integrity")
        old = decode(last_good.snapshot, prior["snapshot_sha256"])
        a = {(s["source_id"],s["kind"]):instant(s["cutoff"]) for s in old["sources"]}
        b = {(s["source_id"],s["kind"]):instant(s["cutoff"]) for s in doc["sources"]}
        if a.keys()!=b.keys() or any(b[k]<a[k] for k in a):
            raise ValueError("Source scope change or stale cutoff")
        if semantic(doc)==semantic(old):
            return last_good
        if instant(doc["cutoff"]) <= instant(old["cutoff"]):
            raise ValueError("Conflicting or obsolete snapshot")
    svg, mapping, display, evidence = render_doc(doc)
    receipt = {"schema":"digest-fc08-garden-review/1","scope":"SYNTHETIC_NOT_LIVE",
               "artwork":"spatophillium-snapshot-a","layout":evidence,"mode":"A_STATELESS",
               "mapping_policy":POLICY,"shape_default":"neutral geometry; not observed age",
               "provider_validator_commit":PROVIDER_COMMIT,"source_commit":source_commit,
               "snapshot_sha256":expected,"svg_sha256":sha(svg),"cutoff":doc["cutoff"],
               "snapshot_schema":doc["schema"],"policy":doc["policy"],
               "metrics":doc["metrics"],"sources":doc["sources"],"projects":doc["projects"],
               "mapping":mapping,"display":display,"credit_delta":0,
               "publication_authorized":False,"artistic_acceptance":False}
    return Candidate(raw,svg,canonical(receipt))


def write_review(candidate, out):
    out.mkdir(exist_ok=False)
    (out/"spatophillium.svg").write_bytes(candidate.svg)
    (out/"receipt.json").write_bytes(candidate.receipt)
    r = json.loads(candidate.receipt)
    print(json.dumps({"snapshot_sha256":r["snapshot_sha256"],"svg_sha256":r["svg_sha256"],
                      "nuclei":len(r["mapping"]),"candidate_pin":candidate.pin,
                      "world":r["layout"]["world"],
                      "publication_authorized":False},sort_keys=True))
