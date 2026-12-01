# Genesis Origin — 0.7.0 STAGING / PARTIAL

## Scope and compatibility

This opt-in Python library extension integrates GENESIS-B01 into the public 0.6.0 baseline. Existing browser workbench, immutable synthetic LIVE DEMO, Studio37 renderer, runtime assets, dependencies, licenses and launcher are unchanged. No real data, automatic retention, production publication or migration is introduced.

- `DurableWork.create(directory)` continues to create legacy archive 0.1. No origin is fabricated. `create_genesis(directory)` explicitly creates a new root, meaning no source asserted, not a proof of originality.
- `DurableWork.create_fork(directory, raw, expected_sha256=..., revision=...)` verifies the source archive against an independently trusted SHA-256, selects a retained revision and stages a new work ID. The first approved draft must match the verified fork draft; subsequent revisions may edit it. The source remains unchanged. Forking a legacy archive records unknown source origin (`null`), not proof of no origin. Existing `fork_plan` is still only a proposal.
- `origin_intent()` returns detached intent for review; `origin()` returns detached finalized origin only after durable confirmation or successful reconciliation. Retry/reopen does not render or create a new origin. Drafts are not persisted before confirmation.

## Storage and confirmation contracts

The `digest-local-preview/0.2` receipt binds the origin intent SHA-256 and, from R2, the actual first commit receipt SHA-256. Existing commit receipt 0.1 binds the exact preview receipt digest. The archive `digest-local-store/0.2` stores the origin envelope `digest-genesis-origin/0.1` with `digest-genesis-intent/0.1` and the complete first commit receipt. The intent binds the source archive SHA, selected source work/revision/commit ID, selected session, SVG, state and commit-receipt SHA, fork draft SHA, and source origin SHA if known. This is bounded immediate-parent provenance, not a recursive genealogy or backup of all historical artifacts.

Current and previous revisions are retained; the origin remains stable even after R1 is no longer retained. Every retained origin-aware preview is checked against origin intent and first receipt; retained R1 is checked against the first receipt and R2 must have the first commit as parent. The existing archive CAS, process lock and atomic replacement include origin. Recovery receipts 0.2 expose origin SHA for new envelopes only. `restore_copy` preserves exact verified archive bytes. Legacy 0.1 behavior is unchanged; old readers cannot read 0.2, and no automatic migration/downgrade is provided. Detached `inspect_previous` salvage rejects 0.2 because a snapshot alone cannot preserve origin.

## Evidence and reproduction

Original GENESIS-B01 native acceptance on PR #6 (`566bad0ff943c1176b3f2a3d784bb3bf64c6b3b3`): 130 regression tests and one stateful Studio37 gate with five actual previews, zero skips/timeouts, both exit 0. Qualified Apple M5 macOS 26.5.1, PSF Python 3.13.17 arm64, 14 pinned dependencies and seven exact fonts. Original dossier SHA-256 `e367d970f77c9dc3ee23a212d770594d2e311258a81d536b004542037fc55500`. The seven source/test files are preserved byte-for-byte; original logs and dossier remain external.

The public PR #7 baseline (`deac292be0cd8ac3a4f96a88f7f4f0f069ecc551`, tree `4ed430abecabb7326b9cd2fb6ca65863ca6b8fd0`) changed only documentation, branding and the product manifest. Native REPIN preflight passed with 122 baseline files, 23 reference blobs, 38 runtime sources, seven fonts, 14 dependencies, and exact seven-file overlay. This is compatibility evidence, not a fresh native renderer execution on PR #7.

From a verified complete checkout using the qualified existing environment and exact fonts, set PY to the absolute approved Python interpreter:

```sh
PYTHONPATH="$PWD:$PWD/tests" "$PY" -B -m unittest test_digest_live test_digest_store test_digest_durable test_digest_recovery test_digest_confirmation_contract test_digest_origin -v
PYTHONPATH="$PWD:$PWD/tests" "$PY" -B -m unittest full_genesis_gate -v
```

The native gate compares exact historic initial/t50 SVG and state digests, fork planning without rendering, confirmation retry without rendering, immutable origin through retention, source preservation and byte-exact restore without rendering. Test files and evidence are not a grant of publication rights or global writer exclusivity.

## Limits and rollback

Trusted local Python caller and cooperative POSIX writers only. Unkeyed SHA-256 binds integrity to independently trusted bytes/receipts, not adversarial resealing, source truth, absolute originality or complete ancestry. No blackout/power-loss certification, portability (Intel/Windows), production Garden/LIVE or historical XML/raster oracle acceptance. The latter remains BLOCKED / NOT_RUN; SVG public staging is separate. D3c2 advisory backup/retention, D4 end-to-end acceptance, E1 provenance/watermark and E2 creative evolution remain separate. Roll back software by reverting the integration and preserve every 0.2 archive independently; 0.6.0 cannot reopen 0.2. Never downgrade or delete origin-aware data as part of rollback.
