# DiGEST — Digital Generative EcoSystem Tool

**Feed it data. See what happens.**

An independent generative engine for turning data into evolving visual ecosystems.

**0.3.2 · STAGING · PRIVATE / PARTIAL** — 26 November 2026. Launcher-only consolidation; no release or FINAL certification. The Native Gate remains BLOCKED on the original XML/raster oracle. The independent HTML probe retains version 0.3.1.

DiGEST is independent of DES and DataBrag. A future source-neutral data exchange may connect DataBrag without coupling the two runtimes; see [the proposal](docs/DATA-EXCHANGE-PROPOSAL.md). The current LIVE DEMO is synthetic and read-only; no collector, real LIVE writer, network acquisition or publishing is implemented. Studio 37 is a private artistic reference; Signal Bars is a stateless technical probe.

## Local verification

Use a separate checkout and Python 3.11+. On macOS, START.command first validates and reuses an existing local .venv; otherwise it discovers a compatible interpreter in standard installation locations or PATH, or accepts an explicit absolute path. Venv creation and pip setup require separate consent. An invalid venv is preserved for diagnosis. Restore the seven exact fonts using a verified ZIP (the original PREVIEWS.zip or an equivalent archive reconstructed from historical Git blobs). No font binaries are committed. Finder first launch, setup, Chrome, stop and second launch were verified on Apple M5 with independent PSF Python 3.13.17 arm64. Other native environments remain unverified. The minimal PSF framework had a default CA trust-store diagnostic failure; pip setup and local runtime passed. See [C-R2 evidence and limits](docs/NATIVE-ACCEPTANCE-C-R2.md).

Run from the checkout with approved dependencies and verified fonts:
```sh
python -B -m unittest discover -s tests -p 'test_*.py'
node --check web/mapping.js
node --check web/app.js
bash -n START.command
```

See [Native Gate](docs/NATIVE-GATE.md), [report](REPORT.md) and [previous prototype instructions](docs/README-0.2.0.md). The legacy workbench at / retains checkpoint and confirmed-state controls; /mapping exposes the 0.3.0 synthetic mapping and timeline demo. REVIEW.html is a historical static 0.2 viewer. The independent 0.3.1 HTML interaction probe is in experiments/browser-probe/OPEN_PLAYGROUND.html, positively tried by the owner but not integrated into the backend.

## Development priorities

Standalone runtime and recovery first; then a complete synthetic LIVE cycle and a versioned DataBrag exchange fixture; only then integrate the playground probe and undertake a separate UX/artistic cycle. No changes to DES production, automatic updates, Actions, public distribution or migration are authorized.

See [NOTICE](NOTICE.md) for pending licensing and output attribution. Historical laboratory materials retain their original working title and version. GitHub repository ID: 1472046653.
