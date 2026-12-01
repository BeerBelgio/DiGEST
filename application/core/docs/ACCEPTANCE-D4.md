# D4 — Integrated lifecycle acceptance

30 November 2026 | 0.9.0 PUBLIC / STAGING / PARTIAL | Phase D technical acceptance complete within scope.

## Authority and identity

The accepted D4-LIFECYCLE-R1 tests ran against 0.8.0 main `698840de863a4df6b469e73c4d326223583bad26`, tree `2e4b8547580290c27396f6d4a33ffc94d9b88b4b` (130 tracked files). This closeout retains the exact two tests; all existing product code and runtime resources remain unchanged. The new documentation and manifest do not constitute a fresh native run. D1, D2, D3a/b/c1, Genesis Origin and D3c2 remain accepted within their individual scopes.

## Common lifecycle scenario

The shared test covers explicit Genesis creation; exact preview/review/confirmation with no second render on confirm; stale concurrent handle rejection (CAS) and reconciliation-required state; latest-confirmation retry in a fresh Python process; three root revisions, persistent origin and parent links; export/readback of five backups across root and fork; exact idempotent restore after explicit simulated source retirement; independent fork of retained revision 2 with source work/revision/commit/archive/origin hashes; continued fork growth; deterministic advisory retention with pinned/recent protection, soft-budget warning and HOLD on missing inventory. It checks backup and recovered/fork archive bytes remain unchanged during planning. Stateful case checks retained growth after input regression. Stateless case checks expected SVG digest on input return. No claim of global exclusivity, full ancestry across missing revisions, or hostile filesystem resistance.

## Observed results

| Gate | Result | Environment / duration |
|---|---|---|
| D4 stateless on full baseline | 1/1 PASS | Linux Python 3.13.5, 1.218 s |
| D4 stateless native | 1/1 PASS | Apple M5 arm64, 0.149 s |
| D4 stateful native (Studio37 SVG) | 1/1 PASS | Apple M5 arm64, 7.718 s |

Native macOS 26.5.1, qualified PSF Python 3.13.17 environment, 14 pinned dependencies, pip check clean, seven exact fonts and 38 runtime sources verified. Both native suites exited 0, with no skips or timeouts. Evidence is held externally; no raw private logs, font binaries or test-generated archives are committed.

- R1 package SHA-256: `8ea9b197cbdff6f3cab3c39fbbcb0af96c4a3da5ad0b81c613c9dce9285d7360`
- Native dossier SHA-256: `fd18b44f41cbcb1ccb59b3a26b545341dd3a03a9df1c28b2797eb883b160ae73`
- Baseline manifest SHA-256: `aa3dfd28d2fc6d6d1aa19d8297f10fe7ceafe96b8ff9af926966a88ca2df88bb`
- `tests/test_d4_lifecycle.py`: `a4613e7f6fa9a5016f3779c769ecd45828ac7824ef18916f05e53284306a8e36`
- `tests/full_d4_gate.py`: `5708eb4fa431f2e483a85679947055bdfea3fba9366e636bec1798845745262b`

## Reproduction (optional, qualified environment)

From an isolated checkout with the approved dependencies and seven verified fonts (see README):

```sh
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest -v test_d4_lifecycle full_d4_gate
```

Both suites use synthetic temporary directories; source retirement is simulated inside the fixture. The test-only additions and documentation closeout do not change the existing archive or renderer contracts.

## Limits and next step

Local synthetic POSIX acceptance only. Historical XML/raster oracle remains BLOCKED / NOT_RUN / DEFERRED; native Cairo raster out of scope. No blackout/power-loss guarantee, portability certification, real acquisition, browser integration, production Garden change, automatic backup deletion, LIVE promotion or FINAL release. Phase E1a/b follows; E2a artistic evolution follows consolidation, E2b deferred. DiGEST × INDEX remains deferred until PUBLIC and LIVE. This document does not authorize publication actions beyond the owner's separate approval.
