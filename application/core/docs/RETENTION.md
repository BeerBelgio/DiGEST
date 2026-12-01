# D3c2 - Backup lifecycle and advisory retention

0.8.0 PUBLIC / STAGING / PARTIAL. Local synthetic POSIX scope, independent of the legacy browser workbench and LIVE DEMO.

## Contract

`digest_retention.plan(directory, catalog, *, keep_latest=2, soft_budget=64*1024*1024)` returns a sealed deterministic `digest-retention-plan/0.2` body and SHA-256. Supply an explicit backup directory and a list of `{name, sha256, pinned}` entries; obtain the expected hashes from separate trusted receipts, not from unverified backup contents. The directory must not contain `live.json` or `live.lock`. The planner verifies exported backup bytes and inspects current/previous sealed revisions and the persistent origin (null for legacy).

- Keep the latest two distinct exported revisions per work by default (not timestamps), plus all copies of pinned revisions. `keep_latest` is configurable, minimum two.
- `KEEP_PINNED`, `KEEP_RECENT`, `REVIEW_OLDER` are advisory only. Older backups require human review. Any detected issue holds every valid recommendation (`HOLD`). Invalid entries are reported in issues, not treated as removal candidates. Invalid input or exceeded hard scan limits can reject the plan.
- Conflicting sealed records at the same observed revision or conflicting origin digests for a work trigger HOLD; legacy/Genesis collisions for one work also conflict. This does not prove complete genealogy across gaps or authenticate a source.
- Soft budget defaults to 64 MiB; logical regular-file bytes, not physical allocation. Scan limits: 128 entries, 128 MiB registered scan, existing 24 MiB archive limit. Budget warning never authorizes deletion. Directory inspection is a bounded snapshot, not an exclusive lock.
- No writes, renderer invocation, backup cleanup, catalog persistence, automatic scheduling or publication. Both deletion_authorized and publication_authorized are false. Existing archive 0.1/0.2 and active two-revision storage are unchanged.

## Acceptance evidence

Baseline main `dba20f8892f502bd39e35c48d4ba240664895ae5`, tree `aac4f00cdbb55e328bbaed575af91c46e85af336`. R1 retains 17 original tests and adds seven for pinned duplicates, mixed schemas, persistent origin beyond first revision, disjoint conflicting origins, same-work schema collision, independent fork and resealed origin tampering. Linux 24/24 PASS; native M5 macOS 26.5.1 arm64, PSF Python 3.13.17, qualified existing venv with 14 pins and seven exact fonts: 24/24 focused regressions and 1/1 Studio37 SVG gate (three actual previews), zero skips and exits 0. Gate checks exact baseline SVG/state, byte-preserving inventory, pinned copies, deterministic plan, budget and persistent origin. Original native dossier SHA-256 `59d048b9b0ce5159a9fdd370ad6f77202b67893bbca986f6ffcf74d8d87c8034`, verified externally; no raw logs or fonts in Git.

Exact accepted overlay SHA-256:

- `digest_retention.py`: `c6e161b59566b3b0ec9c1767be648139223bbb05ec36e83d3798779b1b606561`
- `tests/full_retention_gate.py`: `8b6d89b27ec64699ad9f22adfdf62012cc8cd41e467ccbc8d4e35d9c9cc2d740`
- `tests/test_digest_retention.py`: `4b7f8fef138d151e736c0c646905e1ae435d4e322b78de731c05dc6e62d80640`

## Reproduction

From a full verified checkout, set PY to the qualified venv interpreter and use seven exact local fonts for the native SVG gate:

```sh
PYTHONPATH="$PWD:$PWD/tests" "$PY" -B -m unittest test_digest_retention -v
PYTHONPATH="$PWD:$PWD/tests" "$PY" -B -m unittest full_retention_gate -v
```

D4 is a separate integrated acceptance. Historical XML/raster oracle remains BLOCKED / NOT_RUN; no power-loss, portability, real data or LIVE qualification. Reverting the additive planner removes the advisory API, without migrating or deleting existing archives or backups.
