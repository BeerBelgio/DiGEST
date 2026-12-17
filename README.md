<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/digest-wordmark-white.svg">
  <img src="docs/assets/digest-wordmark-black.svg" alt="DiGEST" width="600">
</picture>

# DiGEST — Digital Generative EcoSystem Tool

**Feed it data. See what happens.**

An independent generative engine for turning data into evolving visual ecosystems.

**0.16.0 · SOURCE PRE-RELEASE / STAGING / PARTIAL** — 17 December 2026. Spatophillium Live Recovery consolidates event-driven, authorized DataBrag acquisition and automatic Garden rendering/publication, with the unchanged 0.14.0 local application and frozen 0.13.0 core. The Garden is [LIVE on the BeerBelgio profile](https://github.com/BeerBelgio). MERGES, COMMITS and RELEASES are qualified within their productive authority; native owner publication is installed at delta zero, with its first real end-to-end event still pending. No periodic scheduler or automatic software release publisher is introduced by this preparation. See [release scope and evidence](docs/RELEASE-0.16.0.md).

## Start DiGEST — local application 0.14.0

Use [application/START.command](application/START.command) and the [local setup instructions](application/START-HERE.md). The unchanged 0.14.0 application provides synthetic dataset/mapping editing, SVG preview, explicit confirmation, named persistent works and a read-only LIVE view of the last confirmed revision. It uses Signal Bars and Spatophillium (original Studio37 renderer); WildFlowers is an unavailable placeholder pending separate approval. No changes to the artistic core or archive formats. The exact already-public 0.13.0 core is frozen under `application/core/`; root legacy workbench and API paths are retained for compatibility. Qualified external Python, verified fonts and an existing separate workspace are required. No dependency or font binaries are bundled.

DiGEST is an independent generative engine. The experimental E1 Python intake accepts sealed synthetic Chronicle fixtures or manual synthetic data without coupling the two runtimes; see [the proposal](docs/DATA-EXCHANGE-PROPOSAL.md). The legacy LIVE DEMO and the separate local confirmed LIVE view remain synthetic and read-only. Neither local application nor legacy workbench acquires real data or publishes to the profile. FC08 is a separate, explicitly authorized production consumer of DataBrag snapshots. Spathiphyllum / Studio 37 is the original botanical generative system by BeerBelgio. The source distribution includes the base system, its historical example counters and original botanical configuration, not the production Garden checkpoints, non-approved real datasets or production botanical memory. Users may supply their own inputs within the current experimental contracts. Historical demos preserve the BeerBelgio graphic claim as artistic provenance, without granting independent brand rights. Signal Bars is a stateless technical probe.

## Spatophillium Live — event-driven Recovery

Authorized DataBrag events now feed the existing renderer and guarded SVG-only profile publisher. The current snapshot is authoritative; unchanged snapshots are replayed without rewriting the artwork. At the 17 December zero-rebind checkpoint, MERGES 135, COMMITS 1407 and RELEASES 25 were preserved, with both ordinary DES relay and DiGEST owner relay enabled. BUILDS, REVISIONS and TEST SESSIONS remain frozen historical aggregates; no change to the artistic renderer or local workflow. [Current checkpoint snapshot](https://github.com/BeerBelgio/DataBrag/blob/bdfd90e45204ba24ec63fc857b4c2a19cb700895/snapshots/current.json) · [Garden](https://github.com/BeerBelgio/BeerBelgio/blob/3c2169978facf2901d6c3d96310c99c9b4f5f81e/assets/development-garden.svg).

### Historical first production Garden — FC08

The first production Garden was generated from the exact published DataBrag `databrag-snapshot/0.1` snapshot under `FC08-INFORMATIONAL/1`. The Centric renderer (A Stateless, U + L4 + L3) uses Portable occupancy geometry and the original botanical engine and font resources. Its production admission uses the pinned DataBrag validator, not the private offline-review binding. Two isolated HTTPS consumptions produced identical snapshot, SVG and receipt bytes. Exact structural equivalence to the accepted real review permits only title, description and outlined footer changes. The first owner promotion and readback passed; profile visualization was confirmed by the owner.

[Published Garden (immutable SVG)](https://github.com/BeerBelgio/BeerBelgio/blob/a5fdf5efb481cafb630a893384ae0e2f883727a7/assets/development-garden.svg) · [DataBrag snapshot](https://github.com/BeerBelgio/DataBrag/blob/9f47a9f9501ab21c8c95ffa9a47f66f31158ca64/snapshots/current.json) · [Production consumer](development/spathiphyllum/FC08-PRODUCTION.md) · [0.15.0 release record](docs/RELEASE-0.15.0.md).

At the historical FC08 first-live checkpoint, LIVE described a publicly displayed snapshot edition, not continuous acquisition. Its cutoff was 4 December 2026, 15:00 UTC; six indicators retained F (frozen historical baseline), with Projects and Activities FULL. The later authorized event-driven Recovery path described above supersedes this historical operational limitation. No inferred collaboration from null, stateful botanical history or n>12 was introduced. The local 0.14.0 application remains a separate synthetic workflow.

## Availability and attribution

DiGEST is source-available under the unmodified [PolyForm Noncommercial 1.0.0](LICENSE.md) for the version expressly published by BeerBelgio. Noncommercial use, modification and redistribution follow the standard license, including its expressly permitted institutional uses. Commercial software use outside its permissions requires a separate agreement. [Generated artwork terms](OUTPUT-TERMS.md) separately permit noncommercial use of BeerBelgio-controlled artistic material with attribution, to the extent rights are held, and describe how to request additional commercial rights. No claim to user-created artwork, mandatory additional watermark, account or telemetry. Commercial use of independent user-owned output is not automatically subject to a fee merely because DiGEST was used. For additional rights, contact [BeerBelgio](https://github.com/BeerBelgio). See [NOTICE](NOTICE.md) and [Third-party dependencies](docs/THIRD-PARTY-NOTICES.md). Private preparation of this source distribution is not an authorization to publish it.

## Legacy core verification (0.13.0)

The following instructions concern the historical root workbench and D/E APIs, not the integrated application launcher.

Use a separate checkout and Python 3.11+. On macOS, START.command first validates and reuses an existing local .venv; otherwise it discovers a compatible interpreter in standard installation locations or PATH, or accepts an explicit absolute path. Venv creation and pip setup require separate consent. An invalid venv is preserved for diagnosis. Restore the seven exact fonts using a verified ZIP. The public recovery procedure below creates this ZIP without requiring private archives. For first use on macOS, recover the fonts or create the verified ZIP, then double-click `START.command` in Finder and select the ZIP if requested. In the recovery command, `python` must refer to a compatible Python 3.11+ interpreter. No font binaries are committed. See [exact font recovery](#exact-font-recovery-from-the-pinned-public-source) below for the public resource recovery path qualified in P0-R1 on M5. Finder first launch, setup, Chrome, stop and second launch were verified on Apple M5 with independent PSF Python 3.13.17 arm64. The separate Intel SVG lifecycle gates have also passed in their limited scope; Finder setup and browser acceptance on Intel remain unverified. See [E2a acceptance](docs/E2A-ARTISTIC-CONTINUITY.md). The minimal PSF framework had a default CA trust-store diagnostic failure; pip setup and local runtime passed. See [C-R2 evidence and limits](docs/NATIVE-ACCEPTANCE-C-R2.md).

Run from the checkout with approved dependencies and verified fonts:
```sh
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest discover -s tests -p 'test_*.py'
node --check web/mapping.js
node --check web/app.js
bash -n START.command
```

See [Native Gate](docs/NATIVE-GATE.md), [report](REPORT.md) and [previous prototype instructions](docs/README-0.2.0.md). The legacy workbench at / retains checkpoint and confirmed-state controls; /mapping exposes the 0.3.0 synthetic mapping and timeline demo. REVIEW.html is a historical static 0.2 viewer. The independent 0.3.1 HTML interaction probe is in experiments/browser-probe/OPEN_PLAYGROUND.html, positively tried by the owner but not integrated into the backend.

## Exact font recovery from the pinned public source

The original M PLUS Rounded 1c fonts are OFL-1.1. The repository retains the original license and the exact [manifest](runtime/resources/assets/fonts/m-plus-rounded-1c/manifest.json). The pinned [public source directory](https://github.com/BeerBelgio/beerbelgio.github.io/tree/a2a6a2d7c5c3f94375ee62a907effc1a64e171bd/assets/fonts/m-plus-rounded-1c) contains the same seven font blobs and license. No need for the owner's private archive if the pinned public files can be retrieved. The exact upstream Fontsource package version has not yet been established.

Public recovery procedure (requires Python 3.11+, macOS system curl and network access to the pinned source). P0-R1 verified this transport and recovery mechanism on an isolated copy of 0.6.0 using the existing qualified M5 environment, with 8/8 resources, 7/7 restored fonts and 2/2 SVG tests. P2A-R1 independently installed all 14 pinned dependencies and qualified this exact recipe, with 140 regressions and six integrated SVG tests passing; P2B verified first Finder setup, browser interaction, restart and persistent confirmed growth on M5. This evidence applies to the qualified source, runtime and exact recipe; later documentation-only changes do not constitute a new native test. From the repository root, create a new verified local ZIP without overwriting an existing file, then use the existing restoration script. No package installation or change to font bytes occurs:

```sh
python - <<'PYFONT' &&
import hashlib, io, json, zipfile, subprocess
from pathlib import Path

root = Path('runtime/resources/assets/fonts/m-plus-rounded-1c')
manifest = (root / 'manifest.json').read_bytes()
if hashlib.sha256(manifest).hexdigest() != '2570ea6507db210a0b3505d7648ae1e90e9e6d4f600c64da8d339c39d5d90d44':
    raise ValueError('Font manifest mismatch')
m = json.loads(manifest)
names = {'OFL.txt'} | {f'm-plus-rounded-1c-latin-{w}-normal.woff2'
                      for w in (100, 300, 400, 500, 700, 800, 900)}
if set(m['files']) != names:
    raise ValueError('Font inventory mismatch')
if Path('DiGEST-fonts-verified.zip').exists():
    raise FileExistsError('Refusing to overwrite verified ZIP')
base = ('https://raw.githubusercontent.com/BeerBelgio/beerbelgio.github.io/'
        'a2a6a2d7c5c3f94375ee62a907effc1a64e171bd/'
        'assets/fonts/m-plus-rounded-1c/')
prefix = 'PREVIEWS/development-garden/assets/fonts/m-plus-rounded-1c/'
files = {}
for name, info in m['files'].items():
    if name != 'OFL.txt' and not name.endswith('.woff2'):
        raise ValueError('Unexpected manifest entry')
    if Path(name).name != name:
        raise ValueError('Invalid filename')
    if type(info['bytes']) is not int or not 0 < info['bytes'] < 2_000_000:
        raise ValueError('Font size bound')
    response = subprocess.run(
        ['/usr/bin/curl', '-q', '--fail', '--silent', '--show-error',
         '--proto', '=https', '--connect-timeout', '10', '--max-time', '30',
         '--max-filesize', str(info['bytes']), '--write-out', '\n%{http_code}',
         base + name], capture_output=True, timeout=40, check=True)
    data, sep, status = response.stdout.rpartition(b'\n')
    if not sep or status != b'200':
        raise ValueError('Unexpected HTTP status')
    if (len(data) != info['bytes'] or
        hashlib.sha256(data).hexdigest() != info['sha256'] or
        hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest() != info['git_blob']):
        raise ValueError('Source mismatch: ' + name)
    files[name] = data
if len(files) != 8 or (root / 'OFL.txt').read_bytes() != files['OFL.txt']:
    raise ValueError('Font inventory or retained license mismatch')
buffer = io.BytesIO()
with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(prefix + name, data)
with Path('DiGEST-fonts-verified.zip').open('xb') as f:
    f.write(buffer.getvalue())
print('Seven font files and OFL verified; local ZIP created.')
PYFONT
python runtime/restore_local_fonts.py DiGEST-fonts-verified.zip
```

If a download, checksum or certificate check fails, stop; do not bypass TLS or substitute other font bytes. The local ZIP and font binaries are ignored by Git and must not be added to the repository. See [NOTICE](NOTICE.md) for provenance and license separation.

## D1 session library (Python only)

The new [session interface](docs/SESSION-D1.md) combines the stateless and stateful synthetic session candidates. It preserves canonical `digest-lab-session/0.1` bytes and supports explicit Studio37 input/state anchors. `build`, `load`, `plan` and `preview` do not write LIVE. The existing browser mapping workbench and immutable LIVE DEMO are unchanged. D1 integrated acceptance passed on the exact PR #4 head on M5; see the dated closeout in the session interface document.

## D2 local confirmation (Python only)

The [D2 interface](docs/LIVE-D2.md) binds draft, preview, approval and commit to the current revisions and preserves exact approved bytes, without a second render. This is a separate in-memory synthetic work, not the existing LIVE DEMO or legacy workbench. Closing an in-memory work loses unpersisted work. D3 adds an opt-in persistent coordinator; D4 integrated acceptance passed on the exact 0.8.0 baseline with the two tests now retained in 0.9.0.

## D3 local persistence and recovery (Python only)

The [D3 interface](docs/PERSISTENCE-D3.md) adds an explicit prepared-confirmation boundary, atomic local archive, verified reopen, backup transport and non-destructive recovery/fork planning. It is not connected to the existing browser workbench or immutable LIVE DEMO. POSIX local filesystem tests passed on Linux and M5; no power-loss or portability guarantee. The `tests/` path is required in PYTHONPATH for child-process regression tests. No automatic backup or cleanup.

## Genesis Origin (Python only)

[Genesis Origin](docs/GENESIS-ORIGIN.md) adds explicit `DurableWork.create_genesis()` and `create_fork()` with persistent, bounded immediate-parent provenance. Legacy `create()` and archive 0.1 remain unchanged. Archive 0.2 preserves origin through exact backup/restore; detached salvage of 0.2 is not supported. No automatic migration, browser integration, real data acquisition or LIVE writer.

## D3c2 backup retention (Python only)

[Retention planning](docs/RETENTION.md) inspects an explicit backup directory and trusted catalog, protects recent and pinned revisions (including copies), and flags older backups for manual review. Observed lineage or inventory discrepancies hold all recommendations. The default 64 MiB soft budget is a warning, not a deletion target. No automatic backup, deletion, catalog persistence, LIVE integration or proof of ancestry across gaps.

## E1 source-neutral intake and persistent provenance (Python only)

[Experimental E1 contracts and acceptance](docs/E1-INTAKE-PROVENANCE.md) describe explicit synthetic Signal Bars creation, atomic confirmation, per-work watermark, bounded fork continuity, exact recovery and advisory retention. Archive 0.3 is provisional; no automatic migration, real data, Chronicle-to-Studio37 mapping, browser or LIVE activation. E1 stateless acceptance is preserved; the new opt-in manual stateful binding is described separately below. The shared-code D4 stateful regression on this candidate is a separate pre-integration gate.

## E2a artistic evolution and continuity (Python only)

[Experimental E2a contracts and acceptance](docs/E2A-ARTISTIC-CONTINUITY.md) describe explicit manual synthetic Studio37 evolution, atomic provenance and artistic memory, exact historical fork without rerendering, independent evolution, recovery and advisory retention. The original renderer, pinned runtime and browser remain unchanged. No Chronicle stateful mapping, recursive or multi-archive historical fork, real data or LIVE activation.

## E2b fixed mapping and provenance (Python only)

[Experimental E2b contracts and acceptance](docs/E2B-FIXED-MAPPING-PROVENANCE.md) describe author-defined fixed mappings, explicit unit and missing-data policies, and atomic persistence of the original synthetic dataset, preset, mapping plan, SVG and artistic state. The preset hash is pinned to Genesis Origin for the life of each work. No preset editing or migration. The historical E2b HOLD for fixed-mapping fork and retention is superseded by the scoped E2c extension below. Existing E1/E2a modes remain available.

## E2c mapping lifecycle (Python only)

[Experimental E2c contracts and acceptance](docs/E2C-MAPPING-LIFECYCLE.md) extend bounded historical fork and advisory retention to fixed-mapping Signal Bars and Studio37, preserving exact artifacts, original preset, provenance and historical artistic memory. No rerender for fork creation, no preset editing, nested or multi-archive forks, automatic deletion or LIVE integration.

## Development priorities

Phase D is complete within its local synthetic acceptance scope. E1 consolidates synthetic stateless intake and provenance; E2a consolidates the manual synthetic stateful binding and bounded artistic continuity. E2b consolidates fixed manual synthetic mapping and its provenance. E2c consolidates bounded fixed-mapping lifecycle extensions; The F0–F4 integrated local application is now available as an experimental source candidate; see the start instructions above. Further creative renderer evolution remains future work. Genesis Origin and D3c2 advisory retention are available as explicit Python APIs. D4 evidence is retained in [D4 acceptance](docs/ACCEPTANCE-D4.md). Each implementation retains its own acceptance scope. The separate FC08 first public Garden and subsequent event-driven Recovery are accepted in their respective scopes. This source-only release preparation changes no runtime, Garden, local LIVE workflow or counter authority. Evolution, Workbench, labor limae, MC02 and the broader readiness qualification remain separate.

See [NOTICE](NOTICE.md) and [OUTPUT-TERMS.md](OUTPUT-TERMS.md) for licensing and output attribution. Historical laboratory materials retain their original working title and version. The first Git commit's manifest listed `.gitignore` before the file was restored at bootstrap (see CHANGELOG); this historical discrepancy is retained rather than rewriting the original commit.
