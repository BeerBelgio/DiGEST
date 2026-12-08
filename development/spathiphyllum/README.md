# Spathiphyllum foundation - development candidate

FC03/FC04 first increment. Not a new DiGEST release, not a production route, not G3c. Software under the repository's existing PolyForm Noncommercial license and notices.

## Scope

- `preserved.py` reconstructs the existing `digest-centric-preserved-store/1` envelope and `preserved-n9/1` snapshot codec from the G3b APPLICATION design. The codec is pure and checks structure, continuity and hashes, not the authenticity of real source authority. It does not create, render, import or publish artwork. The historical represented counters must still equal history.
- `guarded.py` derives each transition inside one cooperative POSIX lock and checks the exact archive SHA-256 (including intermediate confirmation steps), action-specific request, sealed bytes, staged bytes, atomic replace, directory fsync and postcheck. There is no supported arbitrary-body save or inheritance from the historical dynamic writer. Restore is confined to a target without a journal; reconciliation is explicit, never automatic.
- `Request` binds action, exact path, work identity, expected digest, payload digest and all resulting digests. The caller must supply a trusted authorizer that returns exactly True for that request. No production authorizer, real locator, migration tool, runtime adapter or network service is provided. Default is deny. A denied or invalid request may leave the empty cooperative lockfile, but cannot commit a journal. The test fault hook is for controlled synthetic failures only.
- Scope of protection: supported calls from trusted cooperating local processes. Python is not a security sandbox against arbitrary code with the same OS identity. Legacy programs with filesystem write access are not yet isolated by this increment. Do not point them or this candidate at a real journal. An external authority adapter and isolation policy must be reviewed before operational integration.

## Reproduce

From repository root, using Python 3.11+ on POSIX:

```sh
python -B -m unittest -v development.spathiphyllum.test_foundation
```

All fixtures are generated inside temporary directories; no private data, original artwork, fonts or external dependencies. The 16 methods exercise explicit transitions, denial, stale approval, process CAS, corrupt input, isolated restore, path type, stage validation and fault/reconciliation. The Linux development review also exercised the recovered historical APPLICATION codec in both directions using only a synthetic fixture. That external comparison is not part of this public suite. Real/native/graphics tests are not implied.

## Integration plan

The existing 0.14.0 application and historical source manifests are left untouched. This directory is a versioned, isolated staging area, not another application or archive format. Next: review all legacy writer and route call paths; move selected generic code into the canonical application source tree with regenerated build manifests; share only the appropriate persistence primitives with D/E; qualify an exact integrated checkout and macOS. Retain the old work format and originals. A counter-only successor schema, panel-only rendering, operational authority adapter, private data binding, deployment and real access are separate gates. No automatic migration or publication.

## FC04b increment

See [FC04B.md](FC04B.md) for the shared replacement primitive, current-only
selection contract and reproducible scratch-core compatibility check. The
historical source manifests and deployed routes remain unchanged.

## FC04c increment

See [FC04C.md](FC04C.md) for the fixed-work in-process application interface,
exact command surface, uncertainty handling, and synthetic regression suite.
This adapter is not yet attached to the existing server or a real work.

## FC04d increment

See [FC04D.md](FC04D.md) for the narrow panel-only transform, original font
bindings and synthetic structural/raster qualification. No journal successor
or real rendering is enabled.

## FC04e increment

See [FC04E.md](FC04E.md) for the versioned coordinated counter/panel revision,
read-only proposal, guarded admission and synthetic continuity/rollback tests.
V1 remains readable. Operational authority, restart admission and deployment
remain blocked.

## FC04f increment

See [FC04F.md](FC04F.md) for managed durable exact-permit consumption and
restart admission, explicit enrollment and acknowledgment recovery. Prior
boolean authorization is synthetic-only; real issuance and deployment remain
blocked. FC05 is the consolidated qualification before development merge.

## FC07 hosted candidate

[GitHub runtime and activation gates](FC07.md) describes the three-runner
synthetic handoff, the private-data boundary and how to retire this candidate.

## 8 December 2026 — release closeout

FC08 FIRST LIVE CLOSED / DES ACCEPTED. The first production snapshot, candidate and profile promotion are accepted; the owner confirmed artistic acceptance and profile visualization. See [the 0.15.0 release record](../../docs/RELEASE-0.15.0.md) for immutable public pins, evidence scope and rollback. This dated closeout supersedes earlier pending-production wording only for the accepted first FC08 cycle. Earlier phase descriptions and gates remain historical evidence; no new authority, automatic publication, local journal migration, counter activation or artistic change follows.
