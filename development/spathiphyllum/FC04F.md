# FC04f - durable authority and restart admission

Development candidate; synthetic only. No production issuer, server routing,
real enrollment, real work access, deployment or new release.

## Design

The existing work lock serializes journal and admission metadata. The existing
v1/v2 artistic journal schemas and codecs are unchanged. A small separate
`.foundation-authority.json` record stores no artwork or counter/state values:
only the work identity, exact target, acknowledged archive digest, spent
permit IDs with request digests, and an optional pending exact request.
It is sealed, size-bounded, mode 0600, and replaced with the existing checked
POSIX mechanism. It is not a second artistic journal.

Trusted composition explicitly enrolls an empty work or an exact confirmed,
clean v1 archive via `guarded.apply(..., 'enroll', expected, {}, managed=True,
authorize=...)`. Enrollment consumes its own permit and does not rewrite the
journal. The application is then constructed with `managed=True`. No command
can choose the mode, directory, work ID or issuer. A missing, corrupt, copied,
or inconsistent metadata record fails closed. Earlier unmanaged development
calls reject a managed directory's inventory. The old boolean-authorized mode
is retained only to reproduce historical synthetic qualification.

The trusted callback returns `authority.Permit(id, request)` for the exact
`guarded.Request`. The request binds action, work, target, CAS, payload digest
and every planned archive digest. The unique ID is checked against spent IDs
and consumed durably in the pending metadata **before** the first journal
replace, while the existing exclusive lock is held. A spent ID stays spent
even if a discard returns identical v1 bytes. After journal durability and
postcheck, metadata acknowledges the final digest and clears pending.
A pre-write failure after consumption is also an uncertain outcome.

## Restart and recovery

A pending metadata record holds delivery/proposal and ordinary mutation across
process restart, including after the last journal replace removed its intent.
`authority_status(expected)` reads metadata and the known visible archive
under shared lock; no file creation. Unknown archive digest => HOLD. It returns
the exact metadata digest as `ticket_sha256`, the acknowledged/visible digests,
pending/intent flags and spent count. No journal content is returned by status.
`recover_ack(expected, payload={ticket_sha256: ...})` requires a fresh exact
permit. It acknowledges only the old or one of the recorded planned digests,
checks the visible journal, syncs its directory and updates metadata; it never
rewrites the journal or resumes an interrupted transition. If journal intent
remains, a separate authorized `reconcile` is required. Recovery can explicitly
recheck a stable acknowledged record after uncertain final metadata replace.
If the final acknowledgment record is already visible on restart, its journal
was durably acknowledged first; the old pending record, if restored by a
filesystem crash, instead holds the work. No power-loss simulation is claimed.

An interrupted stage that leaves extra files, unknown bytes, missing metadata,
or a moved/copied target is HOLD, not automatic cleanup or repair. A forensic
procedure and separately authorized isolated restore are required. Metadata
is local and path-bound; no automatic compaction or relocation. The size cap
fails closed. Restore to a new directory must not copy or reset the original
spent history as a way to reuse permits. This is a trusted issuer seam, not a
signature verifier or global issuance ledger; IDs must be unique and the
issuer must authenticate/authorize exact requests. It does not sandbox
arbitrary same-user Python or external legacy programs with filesystem write
access. Do not mount those on the managed target. Production composition must
use managed mode only and establish the private custody/issuer policy.

## Qualification

From repository root, with the original local fonts and dependencies verified
by the existing FC04d resource checks:

```sh
python -B -m unittest -v development.spathiphyllum.test_foundation development.spathiphyllum.test_integration development.spathiphyllum.test_application development.spathiphyllum.test_panel development.spathiphyllum.test_revision development.spathiphyllum.test_authority
```

Linux: 68/68 methods (54 previous plus 14). Actual spawned-process exit after
final journal replacement with intent already absent; restart holds delivery
until authorized acknowledgment. Other coverage includes empty work failure,
intermediate intent plus separate reconcile, wrong/boolean permit, replay after
byte-identical discard, final metadata acknowledgment faults, corrupted/missing
metadata, aliases, target binding, exact v1 enrollment without journal rewrite,
unknown visible digest and managed coordinated v1->v2 using the original-layout
synthetic graphics fixture. No real artwork, counters, authority or journal.

FC05 is the consolidated review/qualification of this development baseline.
No merge is a runtime activation. Native tests, actual server integration,
production issuance, historical SVG compatibility and real preflight remain
separate requirements before any real G3c or G4/G5 operation.
