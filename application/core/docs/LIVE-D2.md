# D2 — Local synthetic confirmation · 0.5.0 STAGING

PRIVATE / PARTIAL. Baseline `d4975dd6833202186f7cb7142dd2aef408b4153d`, tree `8a8bb37377ef2e53b69e8d4281c5471cf14ba22a`. Owner-authorized integration of the exact accepted D2 candidate only; D3 persistence/recovery and D4 integrated acceptance remain separate. Existing LIVE DEMO, mapping web UI, renderer, session D1, launcher and legacy workbench unchanged. No acquisition, publication or production data.

## Contract

`digest_live.LiveWork()` starts an empty local synthetic work. `status()` gives work identity, live and draft revisions; `current()` returns the last confirmed snapshot or None. `stage(data, expected_sha256=..., live_revision=..., draft_revision=...)` imports canonical D1 bytes without promotion. `preview(live_revision=..., draft_revision=...)` renders once and checks D1 receipts, session and artifact hashes, and Studio37 anchor/input/state binding. Valid new preview attempts invalidate previous approval, even on render failure. `review(preview_id=..., receipt_sha256=..., live_revision=..., draft_revision=...)` binds explicit review to exact bytes. `confirm(**approval)` performs compare-and-set, creates a new revision with commit/parent IDs and receipt, and returns exactly the approved SVG/state without rendering. Latest exact confirmation retry returns that snapshot without incrementing revision or modifying a later draft; older retries conflict. Returned objects cannot mutate internal confirmed state.

One renderer per work. Studio37 continuation must use the exact current confirmed input/state as anchor; a separate instance is required for another memory/renderer. Virtual ticks may decrease while confirmed revision only increases. No automatic reset, branching or migration. Per-instance lock serializes even rendering, no cross-process locking or persistent data; closing process loses work. One pending preview/last confirmed snapshot/last retry key; 6,000,000-byte SVG and 512 KiB state/session limits, not a general memory/CPU guarantee. Receipts bind intent and integrity, not authentication. Trusted caller/environment only. No UI, public LIVE writer, automatic setup, storage or distribution claim.

## Acceptance and provenance

- Echo D2a isolated candidate 28/28 PASS Linux Python 3.13.5, actual D1 Signal Bars, fault injection and concurrency separately identified. Checkpoint `89f93b39eb113010722a97a03e6c70bd756566e863ecf880c9613a954ef4ac7a`, manifest 25/25.
- First native D2b attempt BLOCKED, gate NOT_RUN, missing C-R2b temporary venv. Dossier `d409ec4eb656442c9d55781796547ab2d6515e63a85ef33c2a317002736e8725`.
- D2b-R1 Codex M5 macOS 26.5.1, dedicated PSF 3.13.17 arm64 venv: 97/97 baseline manifest, 38/38 runtime, 7/7 font verification reported; 14 exact requirements installed from official PyPI wheel URLs, pip check and renderer imports PASS. The permanent development environment is external to this product and not a distribution dependency. Wheel lock and reconstruction recipe retained in private dossier, not copied into Git. Native Cairo/system oracle not installed or run.
- Native gate 2/2 methods, five real Studio37 previews, 5.961 s, exit 0, no skip; initial/t50 reference hashes, rewind with retained memory (same input, evolved state), separate work memories, exact preview/commit and retry without rerender. Dossier SHA-256 `4b8942785b58582199f149782833fc4558b65a5d14bb9c48c921f4e7a9f2bd73`. Echo verified CRC, manifest 21/21, two attached copies and 14/14 report/pin/wheel-lock correspondence; actual wheel bytes and native execution were not independently repeated. Original logs confirm both methods; individual native SVGs not in dossier.
- Integration is relocation of the exact eight files (module, two tests, five synthetic sessions); all SHA-256 below matched checkpoint. Echo reran 28/28 on repository-layout verified six-file D1 subset, with no lab-specific PYTHONPATH. No new full checkout suite, browser, native render, or CI result claimed at this integration. Native accepted bytes and pinned runtime unchanged; if any change to these, rerun pertinent gate.
- digest_live.py: `9ad41c2099bc3ab66d940d308ff451215a2e28c145ab851ac02f6f7badbe0ebb`
- tests/test_digest_live.py: `f5c4b1a275464c2338c521597161ba75d9f641924d4e02c3c8d38d3d0058f73c`
- tests/full_d2_gate.py: `287265ad0bb2069044a2839e1d9ff6f41453e68fad871952fcb634f12c7caf37`
- evidence/bars-t0.json: `284004a5a630068c39e720c937eae794928054cdc78fd36a4af266c4efc4f08e`
- evidence/bars-t50.json: `73937557f91f5a0d5a9187446b1d266268a460f5cb7a759ee149e5c2f19cbef5`
- evidence/studio37-t0.json: `be062832d02d3808475dadce4feed4d2e36b4f032cdbebeb0e9f3b822c54ca89`
- evidence/studio37-t50.json: `975ee7757fbd5fb533602d8e9373b777237c61a16bb533702115fd481fe22fcd`
- evidence/studio37-retained.json: `3e2e345c32a7ecbc1c309f1eca4278f7949979ca904e8a3d8ab5e7f77b3fcdc5`

## Reproduction

From full checkout with compatible approved venv and seven verified original fonts:
```sh
python -B -m unittest discover -s tests -p test_digest_live.py -v
python -B -m unittest discover -s tests -p full_d2_gate.py -v
```
Full D2 gate explicitly invoked, not part of ordinary test discovery. No rerender during confirm. Do not equate missing prerequisites with PASS. Historical XML/raster oracle remains BLOCKED / NOT_RUN / DEFERRED for D/E/F development only. No release or FINAL; rollback by reverting additive D2 changes to 0.4.0. D3a/b experiments are not included.

## D3 boundary extension — 27 November 2026

The preceding D2 acceptance describes the 0.5.0 bytes and remains historical. The 0.6.0 additive interface exposes prepare_confirmation, PreparedConfirmation.snapshot, adopt_confirmation, discard_confirmation and from_validated_snapshot for trusted local composition. Original confirm is unchanged; persistent callers use DurableWork. The new digest_live.py SHA-256 is `f51c3439e0f5378c481fec2d88c92a318ab00a81e42b5060ccec176f6889c4c5`. Targeted D2 regression was included in the D3 114-test and full native gate; see [D3 acceptance](PERSISTENCE-D3.md). Hydration requires full independent store validation; no security sandbox or public import authorization. D4 remains separate.
