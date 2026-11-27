# D1 — Synthetic session interface · 0.4.0 STAGING

PRIVATE / PARTIAL. Baseline `e2400cea233117e3b9632054921a03911ac6b6b0`; DES governance 0.2.0. Owner approved D1 consolidation and later DES alignment. No production, rights or distribution change.

## Contract and use

`digest_session.py` combines D1a and D1b in a Python library, using the original mapping, registry and input contract. No checkpoint-lab directory layout required. It does not change `playground.py`, HTTP API, existing web UI, renderer, launcher, immutable LIVE DEMO or legacy workspaces. Dataset source stays synthetic. Canonical UTF-8 envelope `digest-lab-session/0.1`, 512 KiB serialized budget, independent component digests, exact compatible renderer fingerprint and `publication_authorized: false`. Studio37 requires explicit input+state anchor (no implicit bootstrapping); Signal Bars has `none` anchor. Preserve original D1a and D1b sealed bytes; `preview` returns SVG, optional state, values, mapped values and receipt. Hashes establish integrity against a separately trusted digest, not authenticity or historical truth. State transport validates the existing monotone policy, identity, phase, peaks and biomass. No new artistic policy. No files written.

Example (from repository root, trusted local synthetic session):
```python
import digest_session as d
s = d.mapping.demo()
s['preset'] = d.mapping.bar_preset()
b = d.build(s)
result = d.preview(b, expected_sha256=d.digest(b))
```
For external bytes the expected digest must be obtained independently, not computed from untrusted input. For Studio37 supply a compatible anchor constructed by `make_anchor(input, state)`, then `build(s, anchor)`; `plan` returns input and prior state without geometry. `preview` validates the complete 38-entry runtime fingerprint and all seven font files before actual registry dispatch, checks the returned bundle and state, and binds receipt to session, anchor, input, previous and output. Trusted local code/environment required; not a sandbox, and no guarantee of cross-version/platform output. No automatic font restoration. The existing Signal Bars path still reads the pinned initial Studio37 fixture; resource separation is deferred. Source fingerprint intentionally rejects runtime drift; future compatibility requires explicit review rather than silently changing the 0.1 schema.

## Evidence and gate

- Echo D1a 26/26 and D1b 33/33 (state-only and targeted stateless regression); isolated native Codex D1b Full Renderer 9/9 on M5 / PSF Python 3.13.17 ARM64, verified 38 sources and seven fonts, three historical SVG/state pairs, four seek cases, two distinct histories; exit 0, stderr empty. Prior evidence not counted again or treated as integrated preview acceptance.
- Original private D1b archive SHA-256 `94510ef8670d7a0accdb2da175d03c5c90245ab3dfcd75a956b9e01efd17641e`; native dossier `3af1c0768fa915cca5ebb6c139f89fefa0a1eb0d1cfed6dcd89eb83c19c65d44`. Echo verified manifests 43/43 and 13/13. The full gate ran the original renderer with candidate plans, not this new common preview wrapper.
- Integrated Echo checks (Linux Python 3.13.5, exact local subset): 16/16 PASS, actual bars output; five earlier session files reconstructed byte-identically, two original SVGs/receipts and three plans/state hashes matched. Actual state calculations used the previously verified original pure state function extract, not a geometry test. The complete historical snapshot-hashes file in the local test subset matches the repository blob and SHA-256. No installed dependencies changed. Integrated full preview preflight BLOCKED (incomplete runtime, first missing requirements.txt); zero integrated full-render tests executed. Entire legacy suite and native integrated checks NOT_RUN here.
- New tested files SHA-256: digest_session.py `8c9bb7696dd8add572e85efc63ea5389d199d8430c2c80e8ad34b43d1e1bbd6b`; tests/test_digest_session.py `22a696f5507f9d1872d3bde508e00e33b7080869a6a00fd60c81481941bb100f`; tests/full_session_gate.py `042689ad4eb45d2db583c918c44e568350c9e60688a14c4437ca9002ba0e9bc2`. Source subset manifest `1a64034f5a2a2a5976b07eba8f2d7b807e203b02c3a797e31610c9166665c911` remains the exact original fingerprint.
- Run targeted integration and explicit full preview gate from exact checkout with an existing compatible venv and verified fonts:

```sh
python -B -m unittest discover -s tests -p test_digest_session.py -v
python -B -m unittest discover -s tests -p full_session_gate.py -v
```

The second command checks the common API with five actual SVG renders in two methods (seek 0→50→0→50 and retained history compared to tick zero); compares to independent historical/native receipts. Do not equate missing prerequisite or mocks with success. Original XML/raster oracle remains BLOCKED / NOT_RUN / DEFERRED for development only.

D1 integration review stays open until this gate and relevant baseline regressions pass on the exact candidate. Keep old 0.3.2 baseline for rollback; revert this additive change if necessary. D2 preview confirmation, D3 persistence and D4 integrated acceptance are separate; no storage/commit tests or guarantees yet. E0 remains a design study, not a Chronicle adapter. No new DES writes, Actions or release authorized by this document.

## Integrated D1 closeout — 26 November 2026

The open integrated preview gate above is historical. Codex M5 PSF Python 3.13.17 arm64, exact PR #4 head `45b13edba15bde284f1f0e930b0cefcd23854e79`: 26/26 main tests (includes 16 D1), 2/2 full preview methods, five Studio37 renders, exit 0, no skip. Dossier SHA-256 `464c34820e2ecca44e01ec5ffc4ebad96aafbbcd96c71190defc56b0e9c71e81`. Owner merge `d4975dd6833202186f7cb7142dd2aef408b4153d`, tree `8a8bb37377ef2e53b69e8d4281c5471cf14ba22a` verified identical to native head by DES. D1 DONE in that scope. No new browser/portability/FINAL or oracle acceptance.
