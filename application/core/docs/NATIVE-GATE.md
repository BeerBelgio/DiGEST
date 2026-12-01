# DiGEST — Native Gate 0.3.0 STAGING

**Configurazione AI consigliata** — Codex GPT-6.2 (or current equivalent) · Medium · Native installation and runtime acceptance; High only for complex debugging.

Owner GO required. Work from the exact integrated Git commit of BeerBelgio/DiGEST (ID 1472046653); record commit, clean worktree, OS/architecture, Python, dependencies and browser versions. Verify SHA256SUMS.txt. Do not run today or until owner authorizes. Preserve previous archives and use a new local checkout/workspace outside DES production.

1. Fresh local venv and dependency install with explicit approval; restore verified font inventory from owner's PREVIEWS.zip, never commit fonts. No global installs, bypassing security or private data. Verify START.command executable and test Finder launch on M5. Record any unavailable dependencies.
2. Run all tests/test_*.py and JS/launcher syntax checks; run runtime/test_runtime.py separately with original evidence only if available, otherwise identify missing oracle as BLOCKED. Record actual test outputs, hashes, duration and any failures.
3. Verify standalone render, deterministic replay, last-good on invalid input, checkpoint/export/restore, process restart and persistence; no DES checkout or runtime network dependency.
4. Browser functional check: legacy workbench acceptance per NATIVE-GATE-0.2.0.md, plus /mapping LIVE DEMO read-only, clone SVG hash at tick zero, change values/labels/rates/mappings, switch renderer, distinguish missing vs zero, seek 0→50→0→50, invalid mapping rejection, preset/session import/export, SVG export. Check stale previews, import races, unchanged LIVE and legacy confirmed state. Verify local loopback only.
5. Preserve the 0.3.1 HTML probe as a separate interaction reference, no integration or UX redesign. No real DataBrag integration or publication. Report PASS/FAIL/BLOCKED/NOT_RUN separately; identify exact commands and reproducible defects. Do not modify remote or trigger Actions; propose scoped fixes for owner review.

Focus: standalone technical gate, not visual polish. A positive browser probe trial is not proof of integrated backend portability. The DES and DataBrag remain read-only.

## 26 November 2026 — launcher-only consolidation 0.3.2

The original gate above remains unchanged. [C/C-R1/C-R2 evidence](NATIVE-ACCEPTANCE-C-R2.md) records the exact accepted launcher and M5 environment. A verified archive reconstructed from the historical font blobs was used in C-R1/C-R2b; no substitution of font bytes or oracle files. The new launcher validates an existing local venv before Python discovery, asks separately before venv creation and pip setup, and preserves invalid environments. The Finder requirement passed on the candidate, not on arbitrary Mac configurations. The original XML/raster test remains BLOCKED / NOT_RUN; no waiver or deferral is approved by this consolidation. Native Gate overall BLOCKED. Preserve all historical evidence and distinguish the candidate from the 0.3.1 browser probe.

## 26 November 2026 — owner decision: development continuation

**APPROVED direction; effective when integrated by the owner.** Following verified consolidation PR #2 (main `752727e75abc5f940bc545cf6f93fe33fc3a5732`), the owner explicitly approved the separate documentation decision to defer the historical XML/raster oracle as a development prerequisite. This is a prospective change in sequencing, not a retrospective alteration of test results.

| Scope | Status / rule |
|---|---|
| Original C Native Gate | BLOCKED, preserved unchanged. |
| Original test_raster_and_xml | BLOCKED prerequisites / NOT_RUN execution; DEFERRED for development scheduling only. Four authentic historical reference/standalone SVG files and a functioning native Cairo backend are still needed for the original comparison. |
| C-R2 launcher and functional checks | PASS in their recorded M5 scope and exact candidate identity; no general portability claim. |
| D/E/F development continuation | APPROVED after owner integration of this decision, with separate scoped implementation, review, regression and native acceptance gates. |
| FINAL / distribution | NOT_AUTHORIZED; original oracle remains an open acceptance item to be resolved before any future FINAL certification, unless the owner explicitly approves a separately documented alternative at that time. No automatic promotion. |

Rationale: the original test canonicalizes and rasterizes two pairs of externally supplied historical SVGs; it does not itself render the current engine. C-R1/C-R2b separately demonstrated historical SVG and state digest identity, deterministic replay, functional Chrome rendering and persistence. Those results support continued development of the private prototype, but do not prove the missing XML/raster comparison. No substitute oracle, new expected hash derived from the tested output, Cairo installation, deletion or skipping of the original test is authorized.

Execution rules: retain the frozen 0.3.2 baseline; separate D synthetic local LIVE, E optional source-neutral Chronicle adapter and F creative/UX work. Reuse applicable PASS evidence only while inputs, implementation and relevant environment remain equivalent; changed behavior needs targeted regressions, renderer and state evidence, and native tests where required. Study/prototype offline before integration; each remote patch still requires its own owner GO. No real acquisition, publishing, DES/Garden cutover, DataBrag dependency, rights change, release, or FINAL certification is authorized. Preserve last-good state and explicit rollback. Echo develops/tests where reproducible; Codex or owner only for justified native work.

The software version stays 0.3.2 STAGING / PRIVATE / PARTIAL: this decision is documentation-only. Earlier sections describe historical checkpoints, not a competing current development rule.
