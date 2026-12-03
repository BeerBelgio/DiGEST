# FC04b — shared persistence mechanics and current-only seam

Development candidate, synthetic only. No operational authorizer, server route,
real journal access, export, counter update or release.

- `_posix.py`: shared low-level staged replacement mechanics. This is not an
  authority boundary; it requires the caller's lock, policy and schema-specific
  validation. `guarded.apply` still derives and authorizes each exact transition.
  The existing public `guarded.UncertainCommit` alias is retained.
- `current.py`: pure immutable current selection from exact captured bytes,
  binding work, archive, revision, receipt, artifact, state and represented
  digests. Pending/previous and unresolved intent cannot be delivered as current.
  The artifact is already outlined; there is no renderer or SVG-serving route.
  It is not a sanitizer or authenticity proof. A future adapter must bind the
  live archive again at delivery and qualify passive SVG before displaying it.
- `qualify_core.py`: optional reproducible compatibility bridge, using only a
  verified 0.14.0 application/core inventory and the exact local fonts. Copies
  those bytes into a temporary directory, substitutes only `Store._replace`
  there, and runs the original storage, durable and confirmation suites. The
  shipped D/E core and its manifests are not modified. No font files distributed.

## Reproduction

From repository root, on POSIX:

```sh
python -B -m unittest -v development.spathiphyllum.test_foundation development.spathiphyllum.test_integration
python -B development/spathiphyllum/qualify_core.py
```

The second command requires the public core's original dependencies and local
fonts to be available (see its existing font manifest). It rejects drift in the
pinned core manifest, source bytes or fonts. The first command is stdlib-only.
Linux development: 22/22 synthetic methods (16 existing + 6 new) and 62/62
original core methods on the scratch adapter; not native macOS or CI results.

## Writer route review and boundaries

D/E `Store.save` owns CAS/lock and continuity; `DurableWork.confirm` and
`reconcile` use it. `digest_recovery.restore_copy` also calls the internal
replacement within its restore path. These contracts remain separate from the
preserved journal. The scratch bridge tests the common replacement mechanics,
not a unified operational authority policy or all recovery routes.

Historical R5 `Library.dispatch` writes through dynamic `Journal` (including
`discard` calling `_save` directly), and `restore` calls the legacy restore.
Historical G3b `Work.save` and inherited `_write` remain unsafe as supported
entry points for a guarded journal. Do not mount these legacy writers on the
same target. No legacy runtime is imported by the new modules. The R5/R6
current-selection concept is recovered without the R5 mutation routes or
outlining an already outlined artifact. Portable occupancy/growth is separate
from the preserved current-only path and is not imported yet.

Next: decide canonical source layout for public D/E and its application copy;
qualify a real application adapter with fixed work selection, authority and
legacy isolation on synthetic inputs. Then integrate the minimum necessary
renderer/panel primitives, qualify graphics and native platforms. No real
operation until a distinct owner GO. G3c successor schema remains open.
