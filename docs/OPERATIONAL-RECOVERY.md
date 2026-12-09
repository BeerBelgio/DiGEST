# Operational Completion — owner setup

The first configuration is **shadow**. In this mode DataBrag may write its dedicated `storage` ref and DiGEST may write its dedicated `recovery-shadow` ref after explicit GO. Output on DataBrag `snapshot-output` and the BeerBelgio profile remains the accepted FC08 edition. Renderer stays A Stateless, Centric, Portable and n≤12. The progression from shadow to live is a separate decision and permission change.

## 1. Consolidate while stopped

Keep `RECOVERY_MODE` unset or `stopped` in both repositories. Review all three Drafts. DES #13 follows Ready, exact-head Attribution, owner merge in that order. Record trusted merged main SHAs from DataBrag and DiGEST after approval, because dispatch executions compare checkout, trusted workflow SHA and the operator's configured SHA. Save baseline snapshot commit `9f47a9f9501ab21c8c95ffa9a47f66f31158ca64` and profile commit `a5fdf5efb481cafb630a893384ae0e2f883727a7` as rollback anchors. Configure named branch/environment rules for `storage`, `snapshot-output`, `recovery-shadow`, and profile `main` before configuring writers. Keep protected branch history and deny deletion and non-fast-forward. Validate effective permission behavior on GitHub Free rather than assuming environment or ruleset isolation. [Rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) · [Environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

## 2. Register and install the Apps under the owner account

Prefilled links open the registration form. Review the rendered selections before saving. Private to the account, webhooks and OAuth-on-install disabled, no subscriptions. Install each on **only** the target shown. Metadata read is implicit.

| App | Target and access | Where the key is used |
|---|---|---|
| [BeerBelgio Recovery Intake](https://github.com/settings/apps/new?name=BeerBelgio%20Recovery%20Intake&url=https%3A%2F%2Fgithub.com%2FBeerBelgio%2FDataBrag&public=false&webhook_active=false&request_oauth_on_install=false&actions=write) | DataBrag · Actions write | `recovery-source-notification` in approved DES/INDEX/HUB/B4~M4L workflows. `RECOVERY_INTAKE_CLIENT_ID` and `RECOVERY_INTAKE_PRIVATE_KEY`. |
| [BeerBelgio Recovery Renderer](https://github.com/settings/apps/new?name=BeerBelgio%20Recovery%20Renderer&url=https%3A%2F%2Fgithub.com%2FBeerBelgio%2FDiGEST&public=false&webhook_active=false&request_oauth_on_install=false&actions=write) | DiGEST · Actions write | DataBrag `recovery-databrag` only. `RECOVERY_RENDER_CLIENT_ID` and `RECOVERY_RENDER_PRIVATE_KEY`. |
| [BeerBelgio Recovery SVG](https://github.com/settings/apps/new?name=BeerBelgio%20Recovery%20SVG&url=https%3A%2F%2Fgithub.com%2FBeerBelgio%2FBeerBelgio&public=false&webhook_active=false&request_oauth_on_install=false&contents=write) | BeerBelgio profile · Contents write | DiGEST `recovery-profile` only. `RECOVERY_PUBLISH_CLIENT_ID` and `RECOVERY_PUBLISH_PRIVATE_KEY`. Defer the key configuration until release authorization. |

Use owner-managed environment secrets, restricted to trusted refs. Registry URL parameters and installation are distinct steps. The pinned official token Action limits each minted token to one target and one permission, and revokes it at job end. A key can mint across **all** installations of its App. Never share keys across roles. The token for storage is GitHub's built-in repository token, never the source or profile App. Contents write is not file-specific. Test branch and actor restrictions and require the isolated writer's exact SVG diff and readback. [Official registration parameters](https://docs.github.com/en/apps/sharing-github-apps/registering-a-github-app-using-url-parameters) · [Token Action](https://github.com/actions/create-github-app-token)

The owner can paste the PEM directly into GitHub Settings → Environments → Environment secrets. If using the owner's existing authenticated session, the equivalent is `gh secret set RECOVERY_RENDER_PRIVATE_KEY --env recovery-databrag -R BeerBelgio/DataBrag < "$private_key_file"`. Repeat only with each corresponding name, environment and repository. No key in a chat, a Git ref, a PR description or a delivery. Revoke issued installation tokens, remove the environment secret and revoke/delete the key or suspend the affected installation if needed. Pause both workflows and cancel in-flight jobs when immediate arrest is required.

## 3. Bind authority and take the first shadow step

1. Set repository variables `RECOVERY_DB_HEAD` on DataBrag and DiGEST, and `RECOVERY_DG_HEAD` on DiGEST. Set the numeric bot actor IDs `RECOVERY_INTAKE_SENDER_ID` on DataBrag and `RECOVERY_RENDER_SENDER_ID` on DiGEST using independently verified App metadata.
2. Provide approved canonical JSON as base64 in DataBrag `RECOVERY_AUTHORITY_B64` and its independently approved SHA-256 in `RECOVERY_AUTHORITY_SHA256` on both hosts. Schema fields: `schema: DES-RECOVERY/1`, `seed` (FC08 SHA-256), `des_head` (reviewed parser commit), `frontier` (exact verified main ancestry SHA per repository ID), `bounds` (six metrics with `proof` nullable, `represented` canonical group digests and `covered` fact digests), `decisions` (only independently verified `fact`, `disposition`, `proof`), and `local` (public `source`, `kind`, `native`, `artifact`, `dedup` crosswalk). Approve proofs and scopes before provisioning. A zero needs positive proof of coverage. Leave unsupported metrics FROZEN. The DES catalog tracks the current approved lineage using the pinned parser. New authority revisions may adopt more verified facts without replacing the original frontier or already adopted groups.
3. Before activation verify positive target-only permissions using `GET /installation/repositories` and a harmless isolated dispatch/readback. Confirm negative attempts outside allowed repos, refs, actors, pins and role permissions on isolated fixtures. Do not test writer privileges on live refs during qualification. Verify selected repository and bot actor for each destination, App expiry and revocation. Verify separately that each provider workflow can read the allowed public repo/Pages metadata within quota. [Workflow dispatch contract](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)
4. After the shadow GO, set `RECOVERY_MODE=shadow` on both hosts. Leave `RECOVERY_ALLOW_LIVE` unset. Owner dispatches `recovery-intake.yml` with blank inputs to verify the prospective frontier and initialize the public DataBrag state. Review first state, withheld decisions, exact handoff digest, DiGEST processed/represented receipt and unchanged FC08 public ref/profile. Then request source-specific patch approvals. Production standing operation requires separate authorization before setting live mode or installing the profile writer.
5. The first state leaves raw source bodies and private DESp outside Git. If the only proof is private, stop automatic credit for that identity and request a public-safe decision/crosswalk. No private archive is copied to either recovery ref.

## 4. Source wiring

[Inert workflow example](recovery/source-notification.yml.example) for one small change per source, after review. DES #13 adds its own disabled equivalent. Keep `RECOVERY_SOURCE_ENABLED` unset until the source-specific GO. DES uses main push for catalog/commits and merged DES PR ID for its own merge metric. INDEX/HUB/B4~M4L use main push, release and Pages-success notice. The managed Pages workflows are `pages-build-deployment` in all three, IDs INDEX 365848393, HUB 355928915, B4~M4L 390569397. A completed workflow signals run ID; a successful deployment status signals head SHA and DataBrag independently identifies a successful run under the pinned workflow ID. Producer routes discard other workflows, unhealthy outcomes and ambiguous proofs. Actual delivery of both event types on managed Pages is NOT_RUN. If delivery is missed, a later notice reconciles the source or the owner can reconcile with blank inputs. Snapshot, storage, DiGEST and profile refs are outside the source registry. No notifier is installed by this draft.

## 5. Stop, reconcile, restore

Set mode stopped to prevent new admission and publication. Inspect public ref tips and the matching state/represented receipts before resuming; never blindly rerun a failed attempt. Producer readback recognizes only the exact written successor with the retained parent. Consumer skips unchanged artwork and binds profile publication to the expected current head and SVG bytes. For an expressly approved rollback, use DiGEST mode rollback and a separate pinned canonical decision (`expected`, `expected_svg`, `prior`, `prior_svg`) in `RECOVERY_ROLLBACK_B64` and `RECOVERY_ROLLBACK_SHA256` on the publisher environment. Owner dispatches once. The result is a forward SVG-only commit. Stop again and review out-of-band before restarting the chain. For a storage/snapshot correction preserve existing Git history and obtain independent authority for a forward reconciliation.

Hosted qualification exercises operational persistence, readback, projection and renderer code on fixture peers with no App credentials. Actual App access, public ref protections, verified source frontiers and the real shadow cycle remain NOT_RUN.

## Standing authority review

The approved migration document remains separate. For prospective operation, the owner configures the same canonical `DES-STANDING/1` document and independent approved SHA-256 on DataBrag and DiGEST as repository variables `RECOVERY_STANDING_B64` and `RECOVERY_STANDING_SHA256`. Its exact keys are `schema`, `migration` (the separately approved migration digest), `owner` (numeric DES owner ID), `valid_from`, `expires`, `sources` (approved numeric repository IDs mapped to sorted approved routes from `commit`, `pages`, `release`, `merge`, and `collaboration`), and `keys` (approved GPG key IDs or SSH fingerprints under `GpgSignature` or `SshSignature`). Configure only keys maintained for the owner's exclusive use. GitHub account or signature service evidence does not establish physical authorship outside this approved control. Keep the scope as small as needed. Neither the document nor its digest is supplied by the source notification.

After DES review, configure the separate `RECOVERY_STANDING_ENABLED=yes` switch and reconcile once as owner in shadow to bind the new grant and source boundaries. The same grant can then qualify successive owner-signed commits and Pages builds under the conditions recorded by DES. Live additionally requires its existing, separate enablement. The consumer independently checks migration/standing pins and time of validity before persisting, and the isolated publisher repeats that validation before promotion. Revocation means stop admission and publication, cancel any in-flight jobs, then set the standing switch to no. Checkpoints already bound to standing authority refuse to fall through to legacy migration-only operation. No automatic credit for cases reserved for review. Owner keys, GitHub signature API with the deployed workflow token, real App privileges and the first real shadow remain untested here.

## Real Workflow Integration candidate

Use the [thin caller example](recovery/source-notification.yml.example) for an approved source and fix the reusable DES workflow to the reviewed SHA. The caller does not check out any source or fork code. Keep the existing source App and separate renderer and publisher privileges. Source notifications only identify events. DataBrag reads the facts separately, including the original actor and exact target when the proof format requires them.

For the first shadow setup, hold intake/render/publish until the owner has approved the migration and standing authority pins and validated access to Actions job evidence with the actual runner token. Then set the DataBrag `RECOVERY_WORKFLOW_EVIDENCE` switch for the approved configuration, once the DES registry file and reusable workflow are available on the reviewed ancestry. The tested host fixtures do not prove the future App permissions or retention settings. If job evidence is inaccessible, the affected facts remain in review; do not copy raw log archives to public storage.

DiGEST consumes the existing per-project `collaboration` field. A verified external or mixed integration can set that flag without producing credit for the owner's COMMITS or changing the metrics schema. Replay and multiple contributions to the same project neither increase the flag nor trigger another render. The consumer sees no contributor identities or proof records. Renderer behavior and the n12 limit are preserved. No production renderer, writer or configuration change is contained in this delta.


### Standing key scope — qualification only

The shared DataBrag validator permits `keys: {}` only for grants restricted
to merge and/or release. Other routes, including any mixed grant containing
commit, pages or collaboration, retain the personal signing key requirement.
DiGEST checks the same independent authority and standing pins, owner,
source scope and validity interval as before. No consumer production code
change is needed. A standing grant alone does not authorize counter credit:
the separate migration coverage proof is still required.

No grant is issued or enabled in this candidate. The first proposed scope
is DES merge only; the observational checkpoint and public FC08 remain
unchanged. A separate owner GO and coverage review precede activation.


### Scoped MERGES boundary — qualification only

The shared provider accepts a separately approved graph-bound boundary
inside the migration authority and stores its digest in the checkpoint.
The existing consumer validates that checkpoint and the independent
authority/standing pins without a production renderer change. Hosted
qualification exercises the scoped positive zero (119, BASELINE_DELTA),
a subsequent synthetic eligible merge (120), actual rendering and
idempotent replay on isolated peers. No real grant, new credit or LIVE
configuration is issued by this candidate. FC08 output remains frozen.
