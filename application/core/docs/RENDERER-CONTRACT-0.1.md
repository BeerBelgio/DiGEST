# Experimental renderer boundary — 0.1
PRIVATE / PROPOSED / NOT FROZEN. Implementation evidence: renderer_registry.py.

The host explicitly selects a registered renderer ID and provides a validated payload plus optional previous state. `render(id, doc, previous=None) -> Result(svg, state, report, checkpoint)` is a Python experiment, not a public ABI. State/checkpoint are absent for stateless renderers. Studio 37 accepts only its existing synthetic n08 contract; Signal bars accepts 1–12 named integer metrics, with null representing unavailable. Neither schema is the universal acquisition contract. No dynamic plugin loading, implicit mapping, external data, automatic publication, or cross-renderer checkpoint conversion. Registration is local static code; UI still uses renderer-specific controls, not a generic plugin UI.

## Responsibility boundaries
- Source adapter: acquisition facts, observed time, provenance, authorization; no artistic conclusions. No real adapter implemented.
- Dataset: source-independent envelope and schema identification; preserve units, missing/estimated/verified quality, stable IDs and revisions; current examples deliberately separate.
- Mapping: explicit renderer-specific interpretation from source fields; version and record mapping and exclusions. Not implemented generically.
- Renderer: pure proposal given input + previous state; artistic policy and identity separate from generic host responsibility. Studio 37 code/identity unchanged. Signal bars is an intentionally neutral technical probe, not a product design.
- Host: candidate tied to revision + hash, explicit commit, atomic session persistence, export/replay/restore; existing Studio 37 implementation only. Stateless preview does not read or write botanical state. Future multi-renderer host must namespace sessions by renderer + version + mapping identity; reject mismatches.
- Validation/export: renderer-specific checks, explicit publication gate separate. Studio 37 original whitelist preserved; bars builds XML from strictly validated synthetic IDs, no user markup or links. Bars uses ordinary SVG text, not guaranteed vector font outlines. Neither output authorized to publish.

Future tests: one common dataset mapped explicitly to two renderers; dataset provenance/units, stale and duplicate events, no data versus zero, state namespace isolation, migration/recovery, generic capability discovery and UI. Do not impose current acquisition lab format or n08 fields as standards.
