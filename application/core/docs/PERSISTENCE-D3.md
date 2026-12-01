# D3 — Local persistence and recovery · 0.6.0 STAGING

PRIVATE / PARTIAL. Baseline `ddf5ed2ed72adab35a5850b0ee973874cea913e5`, tree `380b0887190e52f4d1cad1dd40a96d74d2521ea2`. Owner-authorized integration of D3 contract only. Existing D1/Studio37/Signal Bars runtime, legacy workbench, browser UI, immutable LIVE DEMO, launcher and requirements unchanged. No real acquisition or publication.

## Contract

- `digest_live.LiveWork.prepare_confirmation(**approval)` uses the original confirm in an isolated proposal; no mutation or rerender. A frozen in-process PreparedConfirmation exposes a detached snapshot; adoption or discard compares the exact prior state identity and owner under lock. Foreign/stale capabilities fail. `from_validated_snapshot` is trusted composition only: caller must validate the sealed record independently through the store before hydration. This is not a security sandbox.
- `digest_store.Store(directory)`: trusted local POSIX storage, one archive live.json plus live.lock per work. Canonical digest-local-store/0.1 archive contains current and previous sealed revisions; provisional 24 MiB serialized bound. Compare-and-set archive SHA, process lock, temporary write and file fsync, atomic replace, directory fsync. Reject corruption, mismatches and competing revision; retain last good on pre-replace failures. No claim of global exclusivity or guaranteed power-loss durability.
- `digest_durable.DurableWork.create(directory)` and `open(directory)` coordinate explicit stage/preview/review/confirm. DurableWork confirms in-memory only after the saved archive digest matches the expected one. A pending uncertain save blocks mutation until reconcile resolves the exact old or proposed outcome. No automatic adoption of a third revision; current() is last locally acknowledged, not a cross-process live feed. Unconfirmed drafts are not persisted. Closing a process cannot acknowledge a result, but reopening can recover the committed snapshot and latest retry key without rendering.
- `digest_recovery.capture`, `inspect`, `read_backup`, `export_file` and `restore_copy`: exact verified bytes and independent trusted SHA; export no-clobber; explicit work/revision and source-retired assertion, no replacement of different existing archive. The caller must ensure the original is no longer writable; the code cannot enforce global exclusivity. `fork_plan` returns a new starting session and separate provenance receipt for review, not a committed branch or persistent genealogy. No automatic cleanup or retention.

## Evidence and gate

- Checkpoint SHA-256 `82cc277556860512fbff3abcc274148d8969f5b86bb7c01a331a85efac2d6044`; native dossier `60a2772eaf425158656ea6b2f401effd94f4d2f287cc3e37fc2e3d3700dd31fe`. Codex M5 macOS 26.5.1 arm64, PSF Python 3.13.17 existing qualified venv, baseline manifest 106/106, 7/7 font and 14/14 dependencies reported. No new installation.
- Cumulative 114/114 (28 D2, 26 store, 26 durable, 24 recovery, 10 boundary), 0.876 s, exit 0. Full Gate 4/4 methods (2 D2, 1 D3b, 1 D3c), 12 Studio37 previews (5+3+4), 14.720 s, exit 0. No skips. Exact preview/confirm, continuity, retry, reopen, recovery and independent fork plans verified. Native logs/ assertions, not individual SVG/receipt files.
- Native acceptance originally BLOCKED only on missing outer ZIP. Echo revalidated original SHA/CRC and 10/10 manifest matching intake, nested manifests 13/13, 13/13, 10/10, 25/25, native dossier 23/23, and 17/17 candidate overlay fingerprints. Remaining 98 baseline manifest entries match native aggregate. Review receipt SHA-256 `eaa36664ccc972d397fd6fe76bd4fa3b27eaf80938a1140e002510a8b6e65822`. Provenance PASS without rerunning native gate. Dossiers external/private, no raw logs, fonts or environment copied into Git.
- Integration: ten changed/new code/test files below match native candidate by Git blob and SHA-256; existing D2 tests and five sealed fixtures stay identical. Echo assembled verified subset again and ran all 114 targeted tests under Python 3.13.5 Linux: PASS, 6.273 s, with documented PYTHONPATH. A first unqualified discovery run had three failures due to child processes not finding test_digest_live; no code/test edits to make these pass. Reproduction requires the command below. Full checkout baseline suite, additional native run and browser tests NOT_RUN at integration. Native qualification inherited only for unchanged exact candidate bytes and runtime.
- digest_live.py: `f51c3439e0f5378c481fec2d88c92a318ab00a81e42b5060ccec176f6889c4c5`
- digest_durable.py: `39ad1c43335d23359517fc70fe481c17a19078d4c242515bea15c6cffdf0593e`
- digest_store.py: `0cf408a1b78c3333f9fd1887e5a56d87f3420dcf9de3d5f0437ce0fbaf30a785`
- digest_recovery.py: `5981167cd1d205517f2a43e728973595d4dab5b273fce26cc466bbc953835a8e`
- tests/test_digest_store.py: `659be4b6c218cf24885ebe855ac8d124a86bf8bd8a255d7016af8106c740b751`
- tests/test_digest_confirmation_contract.py: `f6eadc270e0639b50d534d099183a0d647f66856de85ebe14422a11fe5bf11ea`
- tests/test_digest_durable.py: `5ea85d2f9e0ee0f6d0c34baa4b17d7712d3d1d28bd7c7ff86bbe54fd9032fb14`
- tests/full_d3b_gate.py: `b43ebf6e3faf7fef88cabed488cf847629f748dc0fe52cff7abab6b01decb70d`
- tests/test_digest_recovery.py: `ae3a539fff2d59764282173139649ab8fed2313fcb767bd4d62bf37e41a2482d`
- tests/full_d3c_gate.py: `675a5c341d73472481ee3da8e4fa0ae334a9a77df700daeac51d6dd2409782f8`

## Reproduction

From full checkout, use approved venv and seven verified original fonts; set PY to the absolute venv interpreter. Run with the test module path available to child processes:

```sh
PYTHONPATH="$PWD:$PWD/tests" "$PY" -B -m unittest discover -s tests -p 'test_*.py' -v
PYTHONPATH="$PWD:$PWD/tests" "$PY" -B -m unittest full_d2_gate full_d3b_gate full_d3c_gate -v
```

For the exact accepted targeted suite, replace the first command's discovery arguments with test_digest_live test_digest_store test_digest_durable test_digest_recovery test_digest_confirmation_contract. SIGKILL tests operate on temporary test directories only. Do not equate process termination tests with blackout/disc-failure certification. Original XML/raster oracle remains BLOCKED / NOT_RUN / DEFERRED for D/E/F private development only. No FINAL or distribution.

D3c2 advisory retention and persistent Genesis Origin are not included. E1 provenance/watermarks, E2 creative evolution and D4 are separate. No schema migration or automatic activation. Roll back software by reverting the D3 integration to 0.5.0; preserve any created archives independently, since 0.5.0 does not implement persistent reopen.

## 0.7.0 continuation — Genesis Origin

The preceding 0.6.0 description and evidence are retained as historical scope. [Genesis Origin](GENESIS-ORIGIN.md) adds explicit origin-aware creation and fork APIs, archive 0.2 and exact recovery of origin metadata. Legacy archive 0.1 and create() remain supported; no silent migration. The old detached inspect_previous salvage rejects 0.2. D3c2 advisory retention and D4 acceptance remain separate. PUBLIC / STAGING source distribution does not certify the historical XML/raster oracle or activate LIVE.

## 0.8.0 continuation - advisory backup lifecycle

Earlier sections are historical acceptance scopes. [D3c2 retention](RETENTION.md) adds an explicit read-only planner over exported backup files and a separately trusted catalog; it protects all copies of pinned and latest distinct revisions per work and places all recommendations on HOLD on observed discrepancies. Legacy and Genesis archives are supported without migration; conflicting observed origins for one work are held. No archive or recovery behavior has changed. D4 remains separate.
