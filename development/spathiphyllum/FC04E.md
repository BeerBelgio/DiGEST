# FC04e - coordinated counter/panel revision

Synthetic development only. No real journal, authorizer, server, deployment,
font distribution, growth, new PID, attribution or artwork publication.
The existing public 0.14.0 application and the v1 codec remain unchanged.

## Contract

The new envelope `digest-centric-counter-panel-store/2` holds a single
explicit successor `counter-panel-n9/2` to a confirmed v1 revision 1.
It is not a general schema migration engine. The successor preserves the
entire original botanical state, history, candidates and historical authority
fields; represented becomes the exact candidate absolute values. The inherited
authority fields are provenance, not new authorization. The new artifact and
report are derived together with a proof bound to the exact source snapshot,
source SVG, non-panel digest and changed labels. No caller-supplied SVG,
counter edits or arbitrary journal body are admitted. The v1 parent is retained
as current until confirmation and as previous thereafter. The original v1
record is not edited. No second counter revision or v2-to-v3 is implemented.

The trusted composition sets `Application(..., authorize=..., core=...)`.
Core is the verified public source/font resource directory, not a command
parameter. Existing v1 commands continue without requiring graphics resources.
New v2 decoding requires the resources and deterministically re-derives the
whole successor from its exact parent, rejecting even self-sealed semantic
drift. This is intentionally strict and may be slower than a hash-only check.
It does not authenticate the historical parent or make SVG safe for arbitrary
browser delivery. Source/resource drift or incompatible platform output fails
closed. Original source code pins and local font checks are reused from FC04d.

| Action | Exact additional fields | Effect |
| --- | --- | --- |
| propose_counter | expected, preview_id | Read-only derivation and review material |
| prepare_counter | expected, payload | Re-derive A+B under exclusive lock, stage pending |
| review | expected, payload | Approval bound to pending receipt |
| confirm | expected, payload | Promote the coherent pair, retain previous |
| discard | expected, payload | Before confirmation, return to exact v1 bytes |
| inspect / current | Existing contract | Current-only, never pending/previous delivery |
| reconcile | Existing contract | Explicitly resolve supported uncertain confirmation states |

`Proposal.payload()` carries only preview ID and source snapshot, new artifact
and non-panel digests. The caller must review the proposal before issuing
an exact prepare authorization. Every mutation still requires its own trusted
`guarded.Request` authorization, including exact expected archive, work, action,
payload and resulting archive digests. Confirmation is not implicit approval.
There is no production issuer, durable authority consumption ledger or trusted
restart admission protocol in this increment. A previously authorized exact
request may be replayable if discard recreates the same archive bytes and the
external issuer grants it again; CAS is not a single-use authorization system.
Final-visible acknowledgment loss across process restart remains open; no
blind retry. The in-memory uncertainty latch and persistent confirm intent
retain their FC04c semantics. All operational use remains blocked.

## Qualification

From repository root, with the original local fonts restored and the public
core dependencies installed:

```sh
python -B -m unittest -v development.spathiphyllum.test_foundation development.spathiphyllum.test_integration development.spathiphyllum.test_application development.spathiphyllum.test_panel development.spathiphyllum.test_revision
```

Optional `DIGEST_FC_CORE` selects the exact trusted resource directory for tests.
Linux: 54/54 methods (44 existing plus 10 new). The new fixture uses arbitrary
synthetic counters and artificial geometry, not production data. Covers
read-only deterministic proposal, exact A+B admission, current during pending,
denial and binding rejection, byte-identical discard, one-transition boundary,
re-sealed semantic drift, v1/v2 resource requirements, stale CAS/cross-action
authority, fault/reopen/reconcile and isolated v1 restore after v2 confirmation.
The earlier original D/E scratch-core qualification is not rerun here.

The old v1-only decoder intentionally rejects v2; do not attach legacy programs
to the new envelope. Rollback uses the exact original v1 bytes in a separate
empty directory, never overwrite the new journal. Native graphics/browser,
historical SVG compatibility, server composition, durable authority/restart
review and full integrated qualification remain open. No real G3c or G4/G5 GO.
