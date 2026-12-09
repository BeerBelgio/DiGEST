"""Conditional SVG-only writer for the isolated hosted Git qualification."""
from pathlib import Path

from memory import require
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


def promote_exact(work, address, git, branch, expected, old_pin, svg, pin):
    require(sha(svg) == pin, 'candidate SVG digest')
    ref = _Writer(branch, git)
    require(ref.ref(work, address) == expected, 'stale profile')
    git(work, 'fetch', '--no-tags', address, expected)
    require(sha(git(work, 'show', expected + ':' + SVG)) == old_pin, 'profile last-good mismatch')
    if old_pin == pin:
        return 'SVG_NOOP', expected

    # Use a fresh checkout index, with no inherited index or hooks. The caller
    # provides a disposable Git workspace dedicated to this ref.
    git(work, 'read-tree', expected)
    blob = git(work, 'hash-object', '-w', '--stdin', data=svg).decode().strip()
    git(work, 'update-index', '--cacheinfo', '100644,' + blob + ',' + SVG)
    tree = git(work, 'write-tree').decode().strip()
    require(git(work, 'diff-tree', '-r', '--name-only', '-z', expected, tree) == SVG.encode() + b'\0',
            'unexpected profile delta')
    child = git(work, 'commit-tree', tree, '-p', expected, data=b'Qualification SVG\n').decode().strip()
    require(ref.ref(work, address) == expected, 'stale profile')
    git(work, 'push', '--porcelain', address, child + ':' + branch)
    require(ref.ref(work, address) == child, 'uncertain profile push')
    git(work, 'fetch', '--no-tags', address, child)
    require(git(work, 'show', child + ':' + SVG) == svg and ref.ref(work, address) == child,
            'profile readback')
    return 'PUBLISHED_SYNTHETIC', child
