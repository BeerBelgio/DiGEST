# Functional baseline — candidate, DES review pending

Core 0.13.1-evolution-candidate.1 is unchanged from accepted f4a8d2472d879c02760a92f9f6a882dfd98791da. Frozen 0.13.0 / F4 0.14.0, runtime, renderer and previous Centric B2 engine identity remain unchanged. No migration, automatic persistence, production activation or UX work.

## Supported capability matrix (application contract 0.2)

| Renderer | Mode / profile | Rendering + confirmation | Checkpoint / reopen / restore / CAS | Fork | Selected history |
|---|---|---|---|---|---|
| Centric | A derived test, stateless | Pure render only | No | No | No |
| Centric | B derived test, root / historical fork | Explicit preview / confirm | Yes | Exact retained root, no render | C1 |
| Signal Bars | D1 unbound session | Explicit preview / confirm | Yes | Existing Genesis API directly, not common route | No |
| Studio37 | D1 unbound session | Explicit preview / confirm | Yes | Existing Genesis API directly, not common route | No |
| Signal Bars | E1 manual synthetic / sealed B4 Chronicle | Bound source preview / confirm | Yes | E1 existing historical draft preview (may render); source floor remains bound | No |
| Studio37 | E2a manual level | Bound stateful preview / confirm | Yes | E2a exact historical root, explicit restage | No |
| Signal Bars | E2b fixed manual mapping / E2c fork | Bound mapping preview / confirm | Yes | E2c exact historical root, explicit restage | No |
| Studio37 | E2b fixed manual mapping / E2c fork | Bound mapping preview / confirm | Yes | E2c exact historical root, explicit restage | No |

Existing D3c2 legacy advisory retention remains a direct core API (review only, no deletion); Centric C2 deferred. Common mapping compile delegates to existing e2b_mapping.compile_plan; no preset editor. Matrix is code capability, not a claim every source or platform is newly qualified. Sealed B4 Chronicle requires exact private fixture and receipts; no new receipt allowlist, substituted snapshot or public exposure. Manual E1 uses the existing API; full Chronicle fixture-dependent regressions require authorized original bytes. No nested forks, missing identity removal policy, n50, morphology, C2 or publication. WildFlowers and other renderer profiles are not added by this mandate.

## Stable integration entry

Use fresh interpreter, explicit existing workspace, pinned provider checkout, exact reference and original fonts. Invoke from a checkout at the reviewed SHA; no absolute machine-specific paths in implementation. Example (all arguments absolute):

    python -B development/evolution/run_application.py --workspace /path/works --provider /path/provider --reference /path/current.json --fonts /path/fonts --capabilities

Future existing application server imports run_application before any core imports, then calls run_application.run(workspace=..., provider=..., reference=..., fonts=..., operation=callback). Callback receives (workspace, Engine) inside the isolated staged core. One process lifetime; do not retain handles after callback, do not mix frozen or candidate imports. No new server or UI. Explicit mode required at create/open/restore; open/fork/recovery require independently trusted pin and work identity; review/confirm receipt remains exact. Bound preview passes existing source arguments directly to stage_e1/e2a/e2b. Errors invalidate facade pending approval; confirmed archive remains last-good. Use separate work folders and explicit retirement for restore. Do not copy fonts into tracked source. Old Workbench launcher and UX unchanged, NOT the functional candidate entry.

## Qualification plan / limits

Accepted 139 targeted regressions, B2/C1 and Centric historical fork evidence are inherited; six candidate modules byte-identical. New suite exercises common D1 Studio37 with exact SVG/state oracle, old-overlay B2 reopen via common API, A autonomous, real E1 manual Bars, E2a stateful, fixed E2b both renderers, historical fork and continuation, independent fresh-process reopen/restore and source preservation. Additional non-overlapping core test modules: D1 session, D4 stateless, retention, E2a binding/continuity, E2b mapping/binding. Those include declared transport doubles as originally specified; actual render paths in functional tests separate. Hosted matrix Linux and macOS: report actual architecture/Python and exact-head results; no claim of owner machine/native acceptance, Windows or network filesystem support. No cross-machine transfer test unless explicitly evidenced. Private fixture-dependent E1 Chronicle and old-version native gates requiring external baseline are not fabricated. Read exact run logs for outcomes. No release or merge.
