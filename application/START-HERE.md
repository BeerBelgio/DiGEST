# DiGEST 0.14.0 — local application

PUBLIC / STAGING / PARTIAL source candidate. Local synthetic SVG workflow; not FINAL or production LIVE. See [F4 scope and evidence](../docs/APPLICATION-F4.md), [software license](core/LICENSE.md) and [output terms](core/OUTPUT-TERMS.md).

## Start on macOS

This source distribution is not an installer. Use a separate qualified Python virtual environment with exact native pins, seven verified fonts and an existing external directory for your works. No downloads or installation occur during launch. Do not edit the application directory, put works inside it or run two authoring servers on the same workspace.

| Architecture | Python | lxml | Shapely | fontTools | Brotli | NumPy |
|---|---|---|---|---|---|---|
| Intel x86_64 | 3.15.2 | 6.2.1 | 2.2.0 | 4.69.1 | 1.2.1 | 2.5.5 |
| Apple Silicon arm64 | 3.13.17 | 6.1.1 | 2.1.2 | 4.63.0 | 1.2.0 | 2.3.5 |

Create the external venv explicitly with the corresponding native Python installation; install the five pinned packages above into that venv only and check `pip check`. This is the qualified configuration, not a general installation compatibility guarantee. Dependencies and binaries are supplied independently under their upstream terms. Recover seven original WOFF2 files using the [pinned public recipe](core/README.md#exact-font-recovery-from-the-pinned-public-source) in a **separate copy** of the legacy core, then point `--fonts` at their directory. Do not restore fonts into the frozen application core.

From `application/`, after verifying the distribution manifest, use your own absolute paths:

```sh
DIGEST_PYTHON=/absolute/path/to/venv/bin/python /bin/bash START.command \
  --fonts /absolute/path/to/verified/fonts \
  --workspace /absolute/path/to/existing/works
```

The launcher retains the accepted F4 default locations under `~/Desktop/DES` for the two development environments; explicit paths allow an independent setup. It requires the exact pinned runtime and checks package, core tree, fonts and external workspace before opening the default browser. If the established defaults are available, double-click `START.command` in Finder. Restore executable mode on both `START.command` and `core/START.command` if your ZIP tool dropped it. Stop with Ctrl+C and wait for `F4 POSTCHECK PASS`. Confirmed revisions survive; unsaved drafts do not. `--headless` prints the address instead of opening the browser. `--verify` checks the package; `--accept-only` performs a targeted two-process gate, `--accept` does that then opens the app. No repeated acceptance needed for routine launches.

## Workflow and rollback

Playground edits a synthetic dataset and fixed mapping, then generates a candidate SVG. Create or open a named work in Library and explicitly confirm/save; renderer and canonical preset stay fixed for that work. LIVE is read-only and loads the last confirmed revision on demand in a separate tab. It never renders or publishes. Stop the app before another version accesses the same workspace. Preserve independent backups. F2/F3 root E2b works reopen in 0.14.0 without conversion; retain the earlier private packages and exact workspace for rollback if you have them. The 0.13.0 tag and root legacy launcher remain available, but the legacy 0.2/0.3 workbench is not an editor of F2/F3 work archives.

`python -I -B launch.py --offline` runs the focused F suite (real Signal Bars, explicitly doubled Studio37 transport). No native or browser certification follows from that run. Existing archive audit is read-only; the targeted native gate authors only temporary works. No owner-specific data or oracle is included. WildFlowers is unavailable pending separate rights/integration approval. No real acquisition, synchronization, remote writes, automatic cleanup or publication.
