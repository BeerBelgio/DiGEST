<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/digest-wordmark-white.svg">
  <img src="docs/assets/digest-wordmark-black.svg" alt="DiGEST" width="600">
</picture>

# DiGEST — Digital Generative EcoSystem Tool

**Feed it data. See what happens.**

**Source revision 0.17.0** · [release record](docs/RELEASE-0.17.0.md) · [published releases](https://github.com/BeerBelgio/DiGEST/releases) · STAGING / PARTIAL. The integrated local application is 0.14.0; its 0.13.0 core remains frozen.

An independent generative engine for turning data into evolving visual ecosystems. Instead of prescribing a chart, DiGEST lets a dataset become part of a creative process: values influence the form of an artwork, while the artistic system decides how to express them.

## Explore DiGEST

The experimental local application provides a Playground for editing example data and mappings, a Library for confirmed works, and a read-only view of the last confirmed revision. Signal Bars and the original botanical Spatophillium renderer are available within the documented application scope. WildFlowers is not available in that baseline. The [Development Garden](https://github.com/BeerBelgio) is a separate, real-data application of DiGEST, not the same as the local synthetic workspace.

## Start locally

This is source software, not a one-click installer. On macOS, follow the [local application setup](application/START-HERE.md): a qualified Python environment, the seven verified fonts and an existing external workspace are required. Launch application/START.command only after completing those steps. The setup page contains the exact tested native package versions and the explicit-path command.

Try a fictional dataset in the Playground, preview an SVG, then explicitly save a named work in Library. The local LIVE view displays the last confirmed revision; it does not fetch real activity data or publish anything. Keep works outside the application directory, and preserve independent backups.

## Data, art and the Garden

DiGEST interprets data; [DataBrag](https://github.com/BeerBelgio/DataBrag) collects and verifies it. [DES](https://github.com/BeerBelgio/Digital-EcoSystem) coordinates the accepted scope and publication decisions. The Garden uses a separate production consumer; its verified state is described in the [DES project diary](https://github.com/BeerBelgio/Digital-EcoSystem/blob/main/PROJECTS/digest/STATUS.md). The separately accepted MC02 Garden displays eight indicators from the qualified DataBrag snapshot and patrimony census. The profile text is maintained separately from the artwork: the managed table contains Source files, Lines of code and Docs at exact precision, including totals before deduplication. The active Patrimony artwork removes the diagnostic footer below the claim; internal review retains its diagnostic labels and accessible SVG descriptions retain their meanings. The last public Garden was verified on 22 December; the post-cleanup technical rebind and next publication are separate gates. No new credit, source enrollment, native compatibility or release is implied by these display changes. The local application, artistic engine, production consumer and published source releases each have their own maturity and verification scope. See [release history](https://github.com/BeerBelgio/DiGEST/releases), [changelog](CHANGELOG.md) and [0.16.0 release evidence](docs/RELEASE-0.16.0.md) and [0.15.0 release evidence](docs/RELEASE-0.15.0.md). The [pre-cleanup documentation](https://github.com/BeerBelgio/DiGEST/blob/2b49979fdc02aca7ed7923fd4fc07b2a6078e446/README.md) preserves earlier checkpoint and native qualification details. Experimental source availability is not a blanket production or native compatibility guarantee.

<details>
<summary>Technical information</summary>

### Local application and environments

The integrated 0.14.0 application baseline uses a frozen 0.13.0 core under application/core/; root legacy workbench and APIs are retained separately. Do not edit the frozen core or restore fonts inside it. The [local setup](application/START-HERE.md) is authoritative for the corresponding native Python/package pins and external workspace. [Exact public font recovery](application/core/README.md#exact-font-recovery-from-the-pinned-public-source) provides the checked recovery recipe, in a separate legacy-core copy. No font binaries are bundled. Do not bypass certificate or checksum failures. The historical root START.command is for legacy verification; it is not the integrated application launcher.

[requirements.txt](requirements.txt) records package versions observed in a Linux Python 3.13.5 environment; it explicitly is not a qualified standalone lock. The production CI uses Python 3.11 and a different dependency policy. For ordinary tests choose one approved reference environment; native packages and Cairo/runtime prerequisites must match the specific path being tested. Do not substitute root requirements for the native application's exact setup. See [native gate](docs/NATIVE-GATE.md) and [F4 evidence](docs/APPLICATION-F4.md). No new installation matrix is implied by these instructions. The source distribution excludes production Garden checkpoints, non-approved real datasets and production botanical memory.

### Engine interfaces and evidence

- [D1 session](docs/SESSION-D1.md), [D2 confirmation](docs/LIVE-D2.md), [D3 persistence/recovery](docs/PERSISTENCE-D3.md): draft, preview, approval and durable local works.
- [Genesis Origin](docs/GENESIS-ORIGIN.md), [retention](docs/RETENTION.md): bounded provenance, backups and advisory review; no automatic deletion.
- [E1 intake](docs/E1-INTAKE-PROVENANCE.md), [E2a artistic continuity](docs/E2A-ARTISTIC-CONTINUITY.md), [E2b mapping](docs/E2B-FIXED-MAPPING-PROVENANCE.md), [E2c lifecycle](docs/E2C-MAPPING-LIFECYCLE.md): experimental contracts with scoped acceptance, not interchangeable with production or the integrated UI.
- [Data exchange proposal](docs/DATA-EXCHANGE-PROPOSAL.md), [FC08 production consumer](development/spathiphyllum/FC08-PRODUCTION.md): distinct intake/production responsibilities and exact admission boundaries.
- [Report](REPORT.md), [D4 acceptance](docs/ACCEPTANCE-D4.md), [native evidence](docs/NATIVE-ACCEPTANCE-C-R2.md): dated tests and limitations. The historical Native Gate and SVG distribution gate are separate from accepted local/production checks.

### Legacy offline verification

Use a separate checkout with approved dependencies and exact verified fonts. This is the documented legacy core test path, not a current application install recipe:

```sh
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest discover -s tests -p 'test_*.py'
node --check web/mapping.js
node --check web/app.js
bash -n START.command
```

</details>

## License and artwork

The published software is source-available under [PolyForm Noncommercial 1.0.0](LICENSE.md), with scope and attribution in [NOTICE](NOTICE.md) and [third-party notices](docs/THIRD-PARTY-NOTICES.md). [Output terms](OUTPUT-TERMS.md) separately describe rights in artistic material and additional commercial permissions. DiGEST does not automatically claim ownership of independent user-created works. No extra commercial right is granted by access to the source.

BeerBelgio · Fun is a serious thing.
