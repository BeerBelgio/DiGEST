# E2b — Fixed mapping and provenance

0.12.0 consolidation candidate; PUBLIC / STAGING / PARTIAL, Python APIs only. Owner review and separate final D4 regression required. The exact accepted E2b overlay preserves original renderers, pinned runtime, dependencies, launcher and browser. No real inputs, Chronicle mapping in this mode, UI or LIVE.

## Declarative author mapping

`e2b_mapping.compile_plan(dataset, preset, anchor=...)` accepts canonical manual synthetic data and `digest-author-mapping/0.1-experimental` presets, with id, revision, renderer, rules and explicit exclusions. Rules select a source metric and allowed unique target, require matching unit labels, integer linear gain 1–100, and explicit missing policy. Every metric must be mapped or explicitly excluded with a reason; the plan records quality, original and mapped values, missing policy and untargeted fields. No implicit unit conversion or executable expressions. Mapped values are bounded by 10^9; preset canonical byte budget 64 KiB. Signal Bars supports `PROPAGATE_NULL` or `HOLD`; Studio37 requires an explicit anchor and HOLD for missing required mapped values. Zero is distinct from missing. Timeline tick and rates are zero. `digest-author-mapping-plan/0.1-experimental` contains dataset/preset/anchor/session hashes, resolved rules and exclusions; HOLD yields no session. `verify_plan` reconstructs and compares the canonical report against an independently supplied digest. This is integrity, not renderer attestation.

## Fixed origin and atomic confirmation

Use `DurableWork.create_e2b(directory, preset=..., source_instance=...)` for a new empty work. Genesis intent `digest-genesis-intent/0.4-fixed-mapping-experimental` pins canonical preset SHA-256, renderer and source instance before any draft; no disk write until explicit review and confirm. `stage_e2b(dataset=..., preset=..., interpret_correction=False, live_revision=..., draft_revision=...)` requires the same canonical preset and source. No editing, switching, migration or reinterpretation of accumulated memory. Studio37 Genesis uses the pinned existing template anchor, successors use confirmed state. Any decrease in mapped Studio37 values requires explicit correction; unchanged mapped input HOLD. Signal Bars remains stateless. The existing stage/preview/review/confirm and CAS contract is retained. The receipt carries `digest-e1-binding/0.4-fixed-mapping-experimental` and `digest-fixed-mapping-evidence/0.1-experimental`: original dataset, complete preset and plan, interpretation, null watermark and evidence digest. Plan and D1 session are reproduced on validation, binding exact receipt, SVG and state hashes without rerender. Archive envelope remains `digest-local-store/0.3`; old readers reject the opt-in schema. Keep compatible readers with backups; no downgrade or automatic migration. Origin preserves preset pin even after first revision expires. Recovery restores exact bytes and supports subsequent evolution. Hashes are integrity evidence, not signatures or proof of unobserved lineage.

## Deliberate limits

E2b fixed-mapping forks and retention recommendations remain HOLD pending E2c lifecycle policy. Earlier E1 and E2a modes are unchanged within their scoped acceptance. No preset editing or migration, real acquisition, Chronicle stateful, automatic cleanup, new renderer, historical XML/raster oracle, LIVE or INDEX integration. Historical hypothetical variant was a plan-only experiment, not a persisted preset change.

## Evidence and reproduction

Baseline 0.11.0 main `8092e33c3e0e39431e4432416e362babc2e6b8fb`, tree `05ff44a62b22cca9c18cca63b7f985d0a337408a`. Accepted overlay tree `1956e2ff98ac6fd38d9a606ff6dd8bc73e12e8a4`, package SHA-256 `847fedc03078443e662d4366e1e3c2feb698ab1c40c5c10ad52d29d4e86b58b0`. Mapping R1 module and tests byte-identical to preview-only checkpoint. Linux suite 309/309 (19.754 s), including 276 D/E1/E2a, 20 R1 and 13 binding tests; real Signal Bars, declared Studio37 double for new offline binding tests. Eleven sampled archive comparisons against 0.11.0 byte-identical: five D/E1 and six E2a root/fork comparisons using the double. Not an exhaustive compatibility proof.

Native Intel R1 1/1 PASS (4.225 s), two actual previews, one per renderer; hypothetical plan only; zero persisted works. Log SHA-256 `b7b0981f8336a44a448020f619f4f8aacb050b05d53fc437d0e79e103820c426`. Native Intel persistent mapping 1/1 PASS (14.192 s), five actual previews, two Signal Bars revisions, three Studio37 revisions with peaks 5/22/22, same Genesis dataset, exact recovery and fresh process for both, fixed preset pin and rejection of changes, missing HOLD, old reader rejection. Log SHA-256 `fa3b6d1cd16948c07da6b3858f3aae8b735c7bf5c0c4152cb589de13019fe7e0`. macOS 15.7.5 x86_64, Python 3.15.2, lxml 6.2.1, Shapely 2.2.0, fontTools 4.69.1, Brotli 1.2.1, NumPy 2.5.5, GEOS 3.14.1, libxml 2.14.6, seven exact fonts. Evidence carried by unchanged overlay bytes, not a fresh native execution. Final D4 on 0.12.0 remains NOT_RUN at preparation; it is a separate original `full_d4_gate` regression.

For the 309-test suite use the same external approved synthetic Chronicle fixture and receipts as [E1](E1-INTAKE-PROVENANCE.md), with `E1_FIXTURE` and `E1_RECEIPTS` set to verified absolute paths:

```sh
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest -v test_ingress test_e1b test_e1_atomic test_digest_live test_digest_store test_digest_durable test_digest_recovery test_digest_confirmation_contract test_digest_origin test_digest_retention test_d4_lifecycle test_e1_continuity test_e2a_binding test_e2a_continuity test_e2b_mapping test_e2b_binding
```

Native `full_e2b_binding_gate` needs the qualified SVG environment, exact fonts, and `E2B_BASELINE` pointing to the pinned 0.11.0 checkout for old-reader rejection. Private logs, fixture bytes and fonts are not part of the public tree.

## Historical E2b closeout

PR #13 merged on 30 November 2026 at `b8d7487ed41615b437b7b6fd3a03b6b596d5b261`, tree `475ecc94314c409fb35137acedee281354fd10e7`. Final D4 Intel SVG regression on that candidate passed 1/1 (31.449 s), external log SHA-256 `e2debd6a2418ccc586320e6445e01aa90f6769208c06cef8779d25a317351261`. This supersedes its preparation-time NOT_RUN, not a D4 rerun on 0.13.0. The scoped fixed-mapping fork and retention HOLD above is superseded by [E2c](E2C-MAPPING-LIFECYCLE.md); no preset editing or migration. Historical evidence is preserved.
