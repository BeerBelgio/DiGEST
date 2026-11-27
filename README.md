# DiGEST — Digital Generative EcoSystem Tool

**Feed it data. See what happens.**

An independent generative engine for turning data into evolving visual ecosystems.

**0.6.0 · STAGING · PRIVATE / PARTIAL** — 27 November 2026. D3 synthetic local persistence and recovery library; no release or FINAL certification. The historical Native Gate remains BLOCKED on the original XML/raster oracle (NOT_RUN). The owner has approved deferring that oracle for development D/E/F only; see [development continuation decision](docs/NATIVE-GATE.md#26-november-2026--owner-decision-development-continuation). The independent HTML probe retains version 0.3.1.

DiGEST is independent of DES and DataBrag. A future source-neutral data exchange may connect DataBrag without coupling the two runtimes; see [the proposal](docs/DATA-EXCHANGE-PROPOSAL.md). The current LIVE DEMO is synthetic and read-only; no collector, real LIVE writer, network acquisition or publishing is implemented. Studio 37 is a private artistic reference; Signal Bars is a stateless technical probe.

## Local verification

Use a separate checkout and Python 3.11+. On macOS, START.command first validates and reuses an existing local .venv; otherwise it discovers a compatible interpreter in standard installation locations or PATH, or accepts an explicit absolute path. Venv creation and pip setup require separate consent. An invalid venv is preserved for diagnosis. Restore the seven exact fonts using a verified ZIP (the original PREVIEWS.zip or an equivalent archive reconstructed from historical Git blobs). No font binaries are committed. Finder first launch, setup, Chrome, stop and second launch were verified on Apple M5 with independent PSF Python 3.13.17 arm64. Other native environments remain unverified. The minimal PSF framework had a default CA trust-store diagnostic failure; pip setup and local runtime passed. See [C-R2 evidence and limits](docs/NATIVE-ACCEPTANCE-C-R2.md).

Run from the checkout with approved dependencies and verified fonts:
```sh
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest discover -s tests -p 'test_*.py'
node --check web/mapping.js
node --check web/app.js
bash -n START.command
```

See [Native Gate](docs/NATIVE-GATE.md), [report](REPORT.md) and [previous prototype instructions](docs/README-0.2.0.md). The legacy workbench at / retains checkpoint and confirmed-state controls; /mapping exposes the 0.3.0 synthetic mapping and timeline demo. REVIEW.html is a historical static 0.2 viewer. The independent 0.3.1 HTML interaction probe is in experiments/browser-probe/OPEN_PLAYGROUND.html, positively tried by the owner but not integrated into the backend.

## D1 session library (Python only)

The new [session interface](docs/SESSION-D1.md) combines the stateless and stateful synthetic session candidates. It preserves canonical `digest-lab-session/0.1` bytes and supports explicit Studio37 input/state anchors. `build`, `load`, `plan` and `preview` do not write LIVE. The existing browser mapping workbench and immutable LIVE DEMO are unchanged. D1 integrated acceptance passed on the exact PR #4 head on M5; see the dated closeout in the session interface document.

## D2 local confirmation (Python only)

The [D2 interface](docs/LIVE-D2.md) binds draft, preview, approval and commit to the current revisions and preserves exact approved bytes, without a second render. This is a separate in-memory synthetic work, not the existing LIVE DEMO or legacy workbench. Closing an in-memory work loses unpersisted work. D3 adds an opt-in persistent coordinator; D4 integrated acceptance remains separate.

## D3 local persistence and recovery (Python only)

The [D3 interface](docs/PERSISTENCE-D3.md) adds an explicit prepared-confirmation boundary, atomic local archive, verified reopen, backup transport and non-destructive recovery/fork planning. It is not connected to the existing browser workbench or immutable LIVE DEMO. POSIX local filesystem tests passed on Linux and M5; no power-loss or portability guarantee. The `tests/` path is required in PYTHONPATH for child-process regression tests. No automatic backup or cleanup.

## Development priorities

The launcher and core native checks are accepted on the exact M5 candidate. Proceed with the synthetic local LIVE cycle (D), source-neutral Chronicle study and separately scoped consumer development (E), then Playground/creative work (F). Each implementation and acceptance retains its own scope and gates; no historical oracle PASS or release is implied. No changes to DES production, automatic updates, Actions, public distribution or migration are authorized.

See [NOTICE](NOTICE.md) for pending licensing and output attribution. Historical laboratory materials retain their original working title and version. GitHub repository ID: 1472046653.
