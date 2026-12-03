# FC04d - panel-only geometry candidate

Synthetic development increment; not a G3c real operation, not a release.
No journal integration or mutation, authority issuer, botanical rendering,
HTTP delivery, new PID, growth, or publication of artwork.

## Contract

`panel.transform(raw, expected=..., history=..., candidates=..., core=...)`
accepts captured bytes, their exact SHA-256, eight absolute historical and
candidate values, and a trusted public application/core resource directory.
The caller is responsible for authenticating these inputs and binding them to
the correct snapshot and authority. The transformer does not authorize them.

- Original 1200x530 layout, all 16 label/value groups, four changes only:
  RELEASES, COMMITS, MERGES, BUILDS. PROJECTS remains 9. No increments.
- Coordinates, weights and tracking recovered from the public
  composition.TEXT_ITEMS contract. Uses the original pinned vectorizer,
  exporter attribute checker and local font manifest; font inventory verified
  by the original loader. No fonts bundled or downloaded.
- Each old group must match exactly one regenerated glyph outline; all groups
  must occupy the same parent and original order. Check actual glyph bounds
  against conservative non-overlapping panel cells. Reject ambiguous,
  missing, reordered, overflowed or transformed panels.
- Replace only the four value groups, reparse and compare canonical whole-tree
  content with those four groups removed. Return immutable SVG bytes, source,
  artifact and non-panel digests, changed labels and glyph bounding regions.
  Original bytes are untouched; new SVG as a whole is not byte-identical.
- Restricted UTF-8 passive SVG subset: rejects active elements, external
  references, mixed/filter markup, metadata outside the supported allowlist,
  recursive clip references, DTD, PI and comments. Not a general SVG
  sanitizer. No rendering of untrusted SVG or arbitrary work input is enabled.

## Qualification

From repository root, with the original local fonts restored and the existing
public core dependencies available:

```sh
python -B -m unittest -v development.spathiphyllum.test_foundation development.spathiphyllum.test_integration development.spathiphyllum.test_application development.spathiphyllum.test_panel
```

Optional DIGEST_FC_CORE selects the verified public core resource directory.
Without the exact font inventory, graphics qualification fails; no substitution.
No network installation by this test.

Linux: 44/44 unittest methods (33 existing plus 11 new). The new tests compare
the typography against the original composition and exporter outline routine,
test deterministic output, exact source/counter binding, overflow, duplicates,
missing groups, ordering, transforms, forbidden markup, recursive clip,
encoding and source manifest drift. Independent position-based canonical
comparison and CairoSVG raster difference at 1200x530 and 2400x1060 verify
no changed pixel outside the union of the four old/new glyph bounding boxes
(with a two-pixel anti-alias margin). Fixture uses artificial geometry and
arbitrary counters, not the historical artwork or production data.

## Open boundaries

This is deliberately a narrow transformer, not a universal historical SVG
reader. The original outlined work's group layout, metadata (including any
root aria-label/title/desc), clipping, collision with other scene geometry and
native raster must be checked in a future separately authorized preflight.
Unsupported metadata/layout causes HOLD; no attempt to reconstruct a raw
historical SVG or weaken the exporter. Mixed/filter is excluded here;
qualification of the historical mixed-export contract is not implied.

Next: define a versioned counter-only successor and exact continuity proof
against v1, coordinate A+B admission through the guarded lifecycle, qualify
restart/uncertain acknowledgments, rollback, native fonts and read-only
delivery. FC05 integrated qualification and G3c real remain open.
