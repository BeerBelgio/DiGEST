"""Public pre-migration receipt and synthetic Git publication. No live writes."""
import os
from pathlib import Path
import tempfile
import unittest

from recovery_git import GitFiles
from snapshot_output import git
from snapshot_provider import sha
from .garden_report import BEGIN, END, REPORT, split_report, update_report
from .patrimony_cycle import compact_loc
from .recovery_publisher import SVG, promote_exact


class Editorial(unittest.TestCase):
    def test_truncation(self):
        for value, label in [(0,'0'), (999,'999'), (1000,'1.0K'), (1099,'1.0K'),
                             (98556,'98.5K'), (99999,'99.9K'), (100000,'100.0K')]:
            self.assertEqual(compact_loc(value), label)

    def test_report_boundaries(self):
        for raw in [b'', BEGIN, END + b'\n' + BEGIN, BEGIN+b'\n'+BEGIN+b'\n'+END,
                    b'prefix'+BEGIN+b'\n'+END, BEGIN+b'\n'+END+b'suffix',
                    BEGIN+b'\n'+END+b'\n'+END, BEGIN+b'\n\xff\n'+END]:
            with self.assertRaises(ValueError):
                split_report(raw)

    def test_paired_push_and_rollback(self):
        self.assertEqual(os.environ['GIT_ALLOW_PROTOCOL'], 'file')
        with tempfile.TemporaryDirectory() as tmp:
            work, remote = Path(tmp)/'work', Path(tmp)/'remote'
            for path in (work, remote):
                path.mkdir()
                git(path, 'init', '--bare', '--template=')
            profile = GitFiles(work, str(remote), git, 'refs/heads/isolated', (SVG, REPORT, 'README.md'))
            old = b'Prose\n' + BEGIN + b'\nold\n' + END + b'\nFooter'
            new = old.replace(b'old', b'new')
            seed = {SVG: b'first', REPORT: old, 'README.md': b'untouched'}
            base = profile.save(None, seed)

            def push(parent, source, target, report, callback=None):
                return promote_exact(work, str(remote), git, profile.ref, parent, sha(source),
                                     target, sha(target), report=report, before_push=callback)

            for bad in (b'missing', new+b' drift', new+END):
                with self.assertRaises(ValueError):
                    push(base, b'first', b'second', bad)
            self.assertEqual(profile.current(), (base, seed))
            _, child = push(base, b'first', b'second', new)
            self.assertEqual(git(remote, 'rev-parse', child+'^').decode().strip(), base)
            self.assertEqual(profile.read(child), {**seed, REPORT: new, SVG: b'second'})
            self.assertEqual(push(child, b'second', b'second', new), ('GARDEN_NOOP', child))
            _, restored = push(child, b'second', b'first', old)
            self.assertEqual(profile.read(restored), seed)
            edited = {**seed, REPORT: old+b'!'}
            with self.assertRaisesRegex(ValueError, 'stale profile'):
                push(restored, b'first', b'second', new, lambda: profile.save(restored, edited))
            self.assertEqual(profile.current()[1], edited)

    def test_upgrade_at_unchanged_census(self):
        from . import recovery_hosted as h
        from mc01_recovery import STATE, SNAPSHOT
        root = Path(os.environ['RUNNER_TEMP'])
        prior = {h.RECEIPT: (root/'live.json').read_bytes(), h.OUTPUT: (root/'live.svg').read_bytes()}
        old, artifact = h.restore(prior)
        raw = (root/'live-snapshot.json').read_bytes()
        files = {STATE: (root/'live-state.json').read_bytes(), SNAPSHOT: raw}
        report = (root/'profile.md').read_bytes()
        doc = h.validate_snapshot(raw, old['snapshot'])
        self.assertEqual(update_report(report, doc, old['patrimony']), report)
        self.assertIn(b'98,556 | 108,847', report)
        self.assertNotIn('panel_format', old['receipt']['processed'])
        ask = dict(commit=old['source'], authority=old['authority'], pin=old['snapshot'],
                   standing=old['standing'])

        class Store:
            def __init__(self, head, data):
                self.tip, self.data = head, data

            def current(self):
                return self.tip, self.data

            def head(self):
                return self.tip

            def save(self, head, data):
                assert self.tip == head and head == 'a'*40
                self.tip, self.data = 'b'*40, data
                return self.tip

        store, source = Store('a'*40, prior), Store(old['source'], files)

        def run(svg, md):
            return h.render_cycle(store, source, ask, None, 'c'*40, sha(svg),
                                  garden_mode='active', profile_report=md)

        with self.assertRaises(ValueError):
            run(artifact.svg, b'bad')
        self.assertEqual(store.head(), 'a'*40)
        self.assertEqual(run(artifact.svg, report), ('b'*40, 'RENDERED'))
        state, updated = h.restore(store.data)
        self.assertEqual(state['patrimony'], old['patrimony'])
        self.assertIn(b'LOC: 98.5K', updated.svg)
        self.assertTrue(artifact.svg != updated.svg)
        self.assertEqual(run(updated.svg, report), ('b'*40, 'REPLAY'))
        print('EDITORIAL_REFRESH_PASS svg=' + sha(updated.svg))
