# Functional baseline — candidate, DES review pending

Core 0.13.1-evolution-candidate.2 is a narrow correction of accepted candidate.1; only digest_session.py dispatch changes. The other five candidate core modules remain byte-identical. Frozen 0.13.0 / F4 0.14.0, runtime, renderer and previous Centric B2 engine identity remain unchanged. No migration, automatic persistence, production activation or UX work.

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

Accepted historical evidence is preserved. After the mixed-renderer defect discovery, rerun the previous 139 core regressions and B2/C1/fork paths because D1 dispatch and facade confirmation guards changed; do not rerun A0/A1 scale or production tests. New suite exercises common D1 Studio37 with exact SVG/state oracle, old-overlay B2 reopen via common API, A autonomous, real E1 manual Bars, E2a stateful, fixed E2b both renderers, historical fork and continuation, independent fresh-process reopen/restore and source preservation. Additional non-overlapping core test modules: D1 session, D4 stateless, retention, E2a binding/continuity, E2b mapping/binding. Those include declared transport doubles as originally specified; actual render paths in functional tests separate. Hosted matrix Linux and macOS: report actual architecture/Python and exact-head results; no claim of owner machine/native acceptance, Windows or network filesystem support. No cross-machine transfer test unless explicitly evidenced. Private fixture-dependent E1 Chronicle and old-version native gates requiring external baseline are not fabricated. Read exact run logs for outcomes. No release or merge.


## Qualification failure and correction

Attempt 1: head 44b7234d8ca32d006c814dc28ce48f5826f8849a, run 48294635765. Linux actual functional routes and 9 independent reopen/restore PASS; 99 gap regressions, 2 FAIL (D1 sealed SVG and D4 stateless lifecycle). macOS arm64 default Python 3.15 dependency build FAIL (Shapely 2.1.2 missing NumPy header); mac functional tests NOT_RUN. Preserve both failures.

Root cause reproduced using frozen Bars serialization: historical SHA-256 aa81ab1105ad8f483d3bad6375e938e7cbebbaf0f2ab1ae68ba28ecca93337fd (ns0 prefix) becomes f251b34c4ec4cb64e867e625da81c1d851d235161c9653ce56414dbc3233b974 (default SVG namespace) after Studio37's frozen vectorizer calls ET.register_namespace globally. Do not change oracle or frozen source. Candidate.2 isolates CPython ElementTree namespace map in D1 render dispatch under a process-local RLock; Bars temporarily removes the SVG registration, Studio37 can register for its own render; both restore the caller map even on failure. Private CPython table use is deliberate and bounded; no public unregister/snapshot API exists. Cooperating D1 render calls only, not a guarantee against unrelated direct ElementTree mutations by other threads. Test actual Studio37 then Bars, explicit foreign registration, exception, concurrent mixed dispatch and exact original hashes. The Centric subprocess and renderer identity are unchanged. Facade additionally invalidates its Centric pending token on rejected preview route. macOS uses explicit Python 3.13 via pinned official setup-python action; report actual interpreter and architecture, no dependency upgrade or M5 qualification claim. All results remain pending exact-head hosted qualification.
