# DES — Studio 37 Playground / Pilot 02
24 November 2026 · PRIVATE · PARTIAL (browser acceptance) · no production changes

Baseline: Pilot 01 verified ZIP, derived from DES `79ee50257b050620df7cd7090cef0b436d0f3a64`. All delivered Pilot 01 checksums verified before reuse. Runtime code copied unchanged; local original WOFF2 restored from owner PREVIEWS.zip by existing verified script. No new artistic modifications. No remote GitHub writes/Actions; no Codex. No true project data used.

## Results

| Check | Result |
|---|---|
| Pilot 01 initial and advanced SHA-256 | PASS |
| Python service workflow, no-op and persistence | PASS |
| HTTP end-to-end preview/apply/save/reset/restore/replay/export | PASS |
| Bad input, stale revision, incorrect candidate digest | PASS |
| Corrupt checkpoint and current-session refusal | PASS |
| HTTP loopback-only binding, foreign origin/token rejection | PASS |
| Network namespace, loopback only, no default route, owner and selected archives masked | PASS (server tests) |
| JavaScript syntax (Node) | PASS |
| Browser interaction and desktop/mobile visual check | BLOCKED: managed Chromium refuses loopback navigation (`ERR_BLOCKED_BY_ADMINISTRATOR`); no policy bypass |
| Native Mac and fresh dependency installation | NOT_RUN |

The combined final Python test invocation timed out after the HTTP test reported ok; workflow subsequently passed separately. See clean individual logs. This is not a failed assertion. Initial two-test run passed before the HTTP test was expanded. No browser screenshots exist; no UI interaction result is asserted. The optional browser acceptance script is delivered for later use. HTTP tests use the actual renderer, not fake SVGs. Initial SVG SHA-256 `3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666`; advanced/regression SVG SHA-256 `447355059b1862db614829b5a74b6d95dcd5dcb6637a8d21412ac73e19b50220`. Both match Pilot 01.

## Decisions / limits

New local layer: HTML/CSS/JS, Python stdlib HTTP on loopback, revision check per process, explicit preview then commit, one named save slot and initial reset. Input contract is unchanged, still synthetic eight nuclei only. Current session stores a JSON envelope containing input and base64 Pilot 01 ZIP. Checksum consistency is not authentication; local file tampering is outside the trusted workspace boundary. Single writer process only; no multiple-process storage lock or power-loss durability guarantee. No arbitrary uploads. This layer is not an approved future generic engine contract. Browser network requests are not verified because Chromium navigation was blocked, though there are no external resources in HTML/CSS/JS. No font binaries or Python dependencies distributed. Native Mac M5 and installation from clean host remain NOT_RUN. The original renderer proof is unaffected.
