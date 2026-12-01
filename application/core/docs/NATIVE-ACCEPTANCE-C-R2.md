# DiGEST — native launcher acceptance

26 November 2026 · 0.3.2 consolidation · STAGING / PRIVATE / PARTIAL

## Scope and provenance

Baseline 0.3.0: `ac75db0613cb585599a83ca00ca17f14d8bacec3`. DES governance 0.2.0 at `41d9383a244795d28f1ed3f8252331f84fb5551b`. The owner authorized launcher consolidation only; the original gate is unchanged. 0.3.1 identifies the separate HTML probe, not this backend. No release or FINAL, no DES/Garden changes, acquisition, DataBrag adapter, license or publishing decision.

The only executable source change is START.command. Accepted candidate SHA-256 `2f486e12cdf325c1f7168319509189e7366c1e57a2d3e2f9c89b32eddc3ffb0a`, original `e2a074f76d3b4c1e77b6bf7635287597f5e1cb9bd72829b0b530d869b05f6161`; mode 100755 retained. Echo prepared and verified the isolated patch (16 distinct cases: 15 stub/control checks, one real Linux venv with stubbed application imports; no native acceptance claimed). Codex and the owner performed native acceptance of the exact candidate; no engine or asset modifications. The consolidation updates documentation and manifest only in addition to that launcher.

## Evidence summary (do not add repeated test counts)

| Scope | Result and limit |
|---|---|
| C | 91/91 baseline checksums, 14 Python dependencies, syntax and independent Signal Bars probes; integrated browser and Studio37 initially blocked. |
| C-R1 | 7/7 exact font bytes recovered from two historical DES revisions and verified with original restore script; 10/10 main and 5/5 selected runtime tests, historical SVG and states, deterministic replay, Chrome real browser flows, persistence, recovery and observed page loopback. Finder blocked on Apple Python 3.9.6. |
| C-R2a | Echo isolated bootstrap candidate 16/16 distinct cases; Bash syntax, patch applicability and reversal. Stub tests are not native startup tests. |
| C-R2b | M5 / macOS 26.5.1 arm64; independent PSF CPython 3.13.17 arm64, minimal official framework; 14 pins, pip check, 7 fonts; first Finder launch with new venv, Chrome T0, stop, second Finder launch and reuse/persistence PASS; negative invalid-venv and declined pip PASS; main 10/10 and selected runtime 5/5, historical three SVGs and states and 0→50→0→50 replay PASS. |
| Environment limits | Apple Python 3.9.6 preserved; observed PATH and shell profiles unchanged (not a full filesystem audit). Default urllib CA trust-store FAIL diagnostic; same HTTPS request using macOS CA bundle for that call PASS. No disabling verification or global CA change. Pip setup and local runtime passed. |
| Original XML/raster | BLOCKED / NOT_RUN: four authentic original SVGs absent, Cairo native library not loadable. Matching historic SVG hashes are separate evidence; no reconstruction of oracle or change to criteria. |
| Other environments | Safari, Intel, Windows and physical touch NOT_RUN. No extrapolation from M5. |

C-R2b evidence supplied as external private dossier: REPORT.md SHA-256 `cd8cd340f0c066b61afbbe047574b435724d9e82aae3923ea56143d4f1db7436`; TEST-MATRIX.md `548aca8669c8c529fb7b73550f40c8b7bd5f4b65a5f81396a74e9082adc81ca7`; ENVIRONMENT.md `e4a6e18235b616ba71d9abf6cbb803fe08c55c14bfe4a13c419f9c92a555f397`; launcher.patch `915369eb00e15e742779fead58cd1ffc737c27baf2b8fc09e7489cd04bbbb404`; RIPRODUZIONE.md `de63cac33ebc2aacc93924bf1119a620844dab210aaf86a7e6626957a6778382`; ROLLBACK.md `4b6c5309ddd8ae03ded50b4f133f1aee78e6a72adb20bcca11378b2f4c4aa15e`. Echo independently checked these six of 38 manifest-listed files; remaining 32 are reported by Codex but not independently inspected. No private logs, fonts, screenshots, local paths or archives are included. Previous C/C-R1 supplied documents and evidence limits remain distinct. No new native test of the documentation-only consolidation is claimed.

## Rollback and next steps

Revert the consolidation commit/PR to recover the original tracked launcher and manifest, keeping historical evidence and existing venv intact; use separate checkout for old baseline. No automatic removal of Python or local environments. Framework removal, if ever required, is a separate owner-approved native procedure with dependency inventory.

DG-UX-001: 13 px horizontal overflow at 390 px mapping viewport; DG-UX-002: missing candidate image before first render. Future studies: split runtime/test dependencies, package self-sufficiency, independent renderer resource bootstrap; no fixes in this change. E0 Chronicle source-neutral design is separate, no compatibility claim. D/E/F integrated development remains subject to the original gate or a separate explicit owner decision. Oracle deferral not authorized in this change.

**Subsequent owner decision (26 November 2026):** the [development continuation decision](NATIVE-GATE.md#26-november-2026--owner-decision-development-continuation) supersedes only the former scheduling restriction on D/E/F. C/C-R1/C-R2b evidence, original BLOCKED gate and NOT_RUN oracle remain unchanged.
