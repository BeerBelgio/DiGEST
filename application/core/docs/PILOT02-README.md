# Studio 37 / Playground — Pilot 02

PRIVATE · SYNTHETIC · NOT LIVE · NOT FINAL. Pilot 01 renderer unchanged. Local UI prototype, backend verified on Linux, browser interaction BLOCKED by managed Chromium policy. No public distribution, no DES integration.

## Launch (optional, local)

Python environment: same versions as Pilot 01 (`requirements.txt`); Linux Python 3.13.5 tested using the previously isolated venv, not fresh installation. Install only if needed, from the directory containing this README:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python runtime/restore_local_fonts.py /path/to/PREVIEWS.zip
.venv/bin/python -B playground.py
```

Open http://127.0.0.1:8765/ in a browser. Stop with Ctrl+C. The archive is needed once for exact original fonts, not during rendering. No font binaries are distributed. No new packages are needed for the HTTP server, which uses Python standard library. No external service, CDN, tokens from GitHub, or DES data. Local loopback only. Use one server process per workspace, do not expose or proxy it. Optional `--workspace /path/to/fresh/local/folder` and `--port 8766`. Files are created only in that workspace. Do not point to a production directory.

## Workflow

- Three fixture buttons load draft inputs only. Edit seven counters, eight fixed synthetic nuclei, phase, observed evidence, cycles and explicit mixed signal. PROJECTS is fixed at 8. Aggregates and individual evidence are intentionally independent in this pilot; no event acquisition or inferred attribution.
- Anteprima computes a candidate using confirmed maturity/biomass/peaks, without changing the last-good file. Apply requires exact candidate digest and matching revision. Editing a draft invalidates the candidate. Scarta bozza discards it.
- Maturity, biomass and historical peaks displayed from the confirmed state or current preview. Lower phase/evidence does not shrink the accumulated plant. Mixed is synthetic, not real collaborator provenance; veins only at maturity >= .8.
- Save creates one manual checkpoint of confirmed input+bundle. Restore replaces confirmed state with that checkpoint; reset returns to initial fixture without deleting saved checkpoint. Both prompt in the UI. Replay proves deterministic confirmed output. Export SVG, input JSON or original Pilot 01 checkpoint ZIP, always of confirmed state. Exported ZIP is compatible with Pilot 01 CLI, not an import format for this UI.
- Session file `current.json` survives restart; `checkpoint.json` is a separate manual save slot. Each holds input and checksum-verified bundle and is atomically replaced by a single writer. Startup/restore re-render the saved input with its saved state to check exact reproducibility. Corrupt current file refuses startup; preserve it and start with a fresh workspace (manual recovery from approved backup, not automatic). No concurrency across server processes, crash/power-loss testing, browser storage, arbitrary checkpoint uploads or public publishing.

## Tests

```sh
.venv/bin/python -B tests/test_playground.py
node --check web/app.js
```

`tests/browser_test.py` is an optional Playwright/Chromium acceptance script, not a runtime dependency. On a host that permits loopback browser navigation, install Playwright separately and set `RENDER_PYTHON` and `CHROMIUM` to the relevant executable paths. The current browser acceptance is BLOCKED; do not count it as passed. See REPORT.md and evidence logs. Browser UI is built but not interactively validated. This is not a new generic activity engine or a native Mac app.
