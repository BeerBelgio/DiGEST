# Native owner milestone relay — candidate only

17 December 2026. **ISOLATED / NO_CREDIT / MERGE HOLD.**

Companion to [DataBrag #39](https://github.com/BeerBelgio/DataBrag/pull/39).
DiGEST is the first proposed source for an ordinary owner-published milestone
(0.16.0 pre-release). No change to release version, source receipt caller,
renderer, artistic core, storage, output, or publishing credentials.

The relay wakes only after the existing native release receipt workflow
(ID 453830964) has completed successfully on its original attempt, with
owner actor and triggering actor. It independently re-reads that native run,
reduces it to a typed run-ID locator, then dispatches the fixed DataBrag
Intake with the existing Intake App. The locator does not authorize credit.
DataBrag independently retrieves original release/run/job/receipt evidence.
No checkout or original-event code is executed with the App token.
The App token is scoped to DataBrag Actions write; no contents-write or
Publisher App capability is requested.

The route remains disabled unless the owner explicitly installs/validates
the existing Intake App credential and client ID for the source environment
`recovery-source-notification`, and sets repo variable
`MC01_OWNER_RELAY_ENABLED=yes`. Do not copy a Publisher App key.
Credential presence and actual hosted dispatch have not been qualified.
This is the first source only: other authorized milestone sources require
their own approved relay enrollment before manual publication is automatic.

Before enablement: provider merge and exact rebind of all existing consumers
and producers, prospective independent owner-control zero seal, verify
RELEASES 25 unchanged, validate original native relay credential, then
owner publishes 0.16.0 normally. Expected native credit once, RELEASES 26.
Rollback: disable the new relay and revoke owner authority; do not remove
prior credits, alter existing receipt workflow or modify the Garden.
