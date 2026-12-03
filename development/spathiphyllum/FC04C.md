# FC04c — fixed-work application adapter

Development candidate, synthetic only. Not connected to the public F1/F2/F3
servers, no operational authority issuer, no real journal, no rendering/export.
Existing journal v1 and original 0.14.0 routes remain unchanged.

## Supported application interface

Trusted composition constructs `Application(root, work_id, authorize=...)`
with one existing physical 0700 directory and one reviewed work identity. The
callback is trusted, non-reentrant and must authorize the exact `guarded.Request`
under its lock; no issuer or authentication protocol is implemented here.
The request dispatch accepts only the following exact dictionaries:

| action | other keys | result |
| --- | --- | --- |
| prepare / review / confirm / discard / reconcile | expected, payload | final archive SHA-256 |
| inspect | expected | revision/receipt metadata, pending approval, reconciliation status |
| current | expected, revision, receipt_sha256, artifact_sha256, state_sha256, represented_sha256 | immutable Selection |

Payloads for mutations retain the exact guarded action contracts. No path, work
selector, authorization callback, raw journal write, restore or fault injection
can be provided through dispatch. Restore remains a separate future isolated
composition path. A stale archive digest fails; no fallback to previous or pending.

Reads take a shared existing lock and capture bounded validated bytes, without
creating files, rewriting the archive or calling a renderer. They check work
identity, directory identity, owner/modes and inventory, rejecting aliases and
mixed legacy work contents. `current` binds all digests to the captured current;
selection is not authorization for publication or a live guarantee after release
of the lock. A future delivery route must recheck the archive binding and prove
passive SVG safety before serving bytes.

An uncertain write latches the instance into HOLD until an independently
approved explicit reconciliation succeeds. Persistent intent also blocks
selection after reopening. If the final replacement is visible but its durable
acknowledgment was lost, a new process cannot infer that loss from the cleared
intent alone. Operational restart/recovery authority must cover that case; this
increment supplies no durable supervisor or automatic recovery.

## Boundary and qualification

`Application` imports only the new guarded/current/codec modules. The existing
F1/F2/F3 route families operate the D/E work and have not been rewired. R5 legacy
writer and G3b raw save are not exposed through this dispatcher. This is isolation
of supported cooperative entry points, not filesystem protection against other
same-user programs or arbitrary Python introspection. Do not mount legacy writers
on the guarded target. No claim that all runtime routes are now integrated.

Run from the repository root on POSIX (stdlib only):

```sh
python -B -m unittest -v development.spathiphyllum.test_foundation development.spathiphyllum.test_integration development.spathiphyllum.test_application
```

Linux: 33/33 methods (22 existing + 11 adapter tests). Synthetic temporary works,
exact request binding, stale reads and commands, denied/extra fields, no write on
read, root identity, wrong work, aliases and modes, mixed legacy inventory,
post-commit faults and explicit reconciliation including reopen with intent.
Native macOS, real authority, full route integration, passive SVG and G3c
counter-only successor qualification remain open. No release or merge implied.
