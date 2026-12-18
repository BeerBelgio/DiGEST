"""Conditional Garden publication through a single fast-forward."""
from pathlib import Path

from memory import require
from .garden_report import LIMIT, REPORT, split_report
from snapshot_output import _Writer, git, local_remote
from snapshot_provider import sha

REF = 'refs/heads/qualification-profile'
SVG = 'assets/development-garden.svg'


def promote(work, remote, expected, old_pin, svg, pin, *, mode):
    require(mode in ('active-test', 'paused-test', 'stopped-test'), 'qualification mode required')
    require(sha(svg) == pin, 'candidate SVG digest')
    if mode != 'active-test':
        return 'HELD', expected
    work, target = Path(work).resolve(), Path(remote).resolve()
    require(target.is_relative_to(work.parent), 'qualification remote outside scratch')
    address = local_remote(target)
    require(not git(target, 'remote').strip(), 'qualification remote must not forward')
    return promote_exact(work, address, git, REF, expected, old_pin, svg, pin)


def profile_file(work, git, head, path):
    limit = {SVG: 4 * 1024 * 1024, REPORT: LIMIT}[path]
    require(git(work, 'ls-tree', head, '--', path).startswith(b'100644 blob '),
            'unexpected profile file mode')
    selector = head + ':' + path
    require(0 < int(git(work, 'cat-file', '-s', selector)) <= limit, 'profile size bound')
    return git(work, 'show', selector)


def promote_exact(work, address, git, branch, expected, old_pin, svg, pin, *,
                  report=None, before_push=None):
    require(sha(svg) == pin, 'candidate SVG digest')
    ref = _Writer(branch, git)
    require(ref.ref(work, address) == expected, 'stale profile')
    git(work, 'fetch', '--no-tags', address, expected)
    old = profile_file(work, git, expected, SVG)
    require(sha(old) == old_pin, 'profile last-good mismatch')
    targets = {SVG: svg}
    changes = {SVG: svg} if old != svg else {}
    if report is not None:
        previous = profile_file(work, git, expected, REPORT)
        require(split_report(previous)[::2] == split_report(report)[::2], 'editorial prose drift')
        targets[REPORT] = report
        if previous != report:
            changes[REPORT] = report
    if not changes:
        require(ref.ref(work, address) == expected, 'stale profile')
        return ('GARDEN_NOOP' if report is not None else 'SVG_NOOP'), expected

    git(work, 'read-tree', expected)
    for path, data in changes.items():
        blob = git(work, 'hash-object', '-w', '--stdin', data=data).decode().strip()
        git(work, 'update-index', '--cacheinfo', '100644,' + blob + ',' + path)
    tree = git(work, 'write-tree').decode().strip()
    delta = git(work, 'diff-tree', '--no-renames', '-r', '--name-only', '-z', expected, tree)
    require(delta == b''.join(p.encode() + b'\0' for p in sorted(changes)), 'unexpected profile delta')
    child = git(work, 'commit-tree', tree, '-p', expected, data=b'Update Development Garden\n').decode().strip()
    if before_push:
        before_push()
    require(ref.ref(work, address) == expected, 'stale profile')
    git(work, 'push', '--porcelain', address, child + ':' + branch)
    require(ref.ref(work, address) == child, 'uncertain profile push')
    git(work, 'fetch', '--no-tags', address, child)
    require(all(profile_file(work, git, child, p) == data for p, data in targets.items())
            and ref.ref(work, address) == child, 'profile readback')
    return ('GARDEN_PUBLISHED' if report is not None else 'PUBLISHED_SYNTHETIC'), child
