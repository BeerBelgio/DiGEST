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
        self.check_upgrade('live', None, b'98,556 | 108,847', b'LINES OF CODE: 98.5K')

    def test_readability_at_unchanged_census(self):
        from .patrimony_cycle import needs_layout_upgrade
        for bad in (None, '', 'loc-k/4'):
            with self.assertRaisesRegex(ValueError, 'unknown panel format'):
                needs_layout_upgrade({'panel_format': bad})
        for old in ({}, {'panel_format': 'loc-k/1'}, {'panel_format': 'loc-k/2'}):
            self.assertTrue(needs_layout_upgrade(old))
        self.assertFalse(needs_layout_upgrade({'panel_format': 'loc-k/3'}))
        self.check_upgrade('compact', 'loc-k/1', b'98,805 | 109,096', b'LINES OF CODE: 98.8K')

    def test_footer_removal_at_unchanged_census(self):
        self.check_upgrade('readable', 'loc-k/2', b'98,868 | 109,159', b'LINES OF CODE: 98.8K')

    def check_upgrade(self, prefix, previous_format, totals, compact):
        from . import recovery_hosted as h
        from mc01_recovery import STATE, SNAPSHOT
        root = Path(os.environ['RUNNER_TEMP'])
        prior = {h.RECEIPT: (root/f'{prefix}.json').read_bytes(), h.OUTPUT: (root/f'{prefix}.svg').read_bytes()}
        old, artifact = h.restore(prior)
        raw = (root/f'{prefix}-snapshot.json').read_bytes()
        files = {STATE: (root/f'{prefix}-state.json').read_bytes(), SNAPSHOT: raw}
        report = (root/({'live': 'profile.md', 'compact': 'compact.md', 'readable': 'readable.md'}[prefix])).read_bytes()
        doc = h.validate_snapshot(raw, old['snapshot'])
        updated_report = update_report(report, doc, old['patrimony'])
        self.assertEqual(split_report(report)[::2], split_report(updated_report)[::2])
        self.assertEqual(update_report(updated_report, doc, old['patrimony']), updated_report)
        if previous_format == 'loc-k/2':
            self.assertEqual(updated_report, report)
        else:
            self.assertNotEqual(updated_report, report)
        self.assertEqual([row.split(b'|')[1].strip() for row in split_report(updated_report)[1].splitlines()[3:]],
                         [b'Source files', b'Lines of code', b'Docs'])
        self.assertIn(totals, updated_report)
        self.assertEqual(old['receipt']['processed'].get('panel_format'), previous_format)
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
        self.assertIn(compact, updated.svg)
        for key in ('processed', 'represented'):
            self.assertEqual(state['receipt'][key]['panel_format'], 'loc-k/3')
        if previous_format == 'loc-k/1':
            # Independent reconstruction from the approved, outlined source.
            # Check every outline, the expanded caption, the description and the claim offset.
            from xml.etree import ElementTree as ET
            import re
            expected = ET.fromstring(artifact.svg)
            groups = [g for g in expected.iter('{http://www.w3.org/2000/svg}g')
                      if len(g) == 17 and g.get('fill') == '#1C1713']
            self.assertEqual(len(groups), 1)
            claims = [g for g in expected.iter('{http://www.w3.org/2000/svg}g')
                      if g.get('transform', '').endswith('translate(-19 419) scale(.49)')]
            self.assertEqual(len(claims), 1)
            claims[0].set('transform', 'translate(0 10) ' + claims[0].get('transform'))
            for i, group in enumerate(list(groups[0])[:16]):
                start = (39, 166)[i // 2 % 2]
                target = (39, 221)[i // 2 % 2]
                baseline = (72, 110)[i % 2] + 100 * (i // 4)
                size = (0.018, 0.039)[i % 2]
                for path in group:
                    x, _, scale, _ = map(float, re.findall(r'-?[0-9.]+', path.get('transform')))
                    advance = round((x - start) / scale)
                    path.set('transform', f'translate({target + advance*size:.3f} {baseline:.3f}) '
                                          f'scale({size:.7f} {-size:.7f})')
            # Rebuild the one renamed label at full size from the pinned font.
            from .snapshot_garden import E
            vector = E._legacy_vectorizer()
            node = ET.Element(E.TAG('text'), {'x': '39', 'y': '272', 'font-size': '18'})
            label = vector.outlines(vector.load_fonts()[700], 'LINES OF CODE', node)
            label.attrib.pop('aria-label')
            label.attrib.pop('data-font')
            groups[0][8] = label
            desc = expected.find(E.TAG('desc'))
            desc.text = desc.text.replace('; LOC: ', '; LINES OF CODE: ')
            groups[0].remove(groups[0][-1])
            self.assertTrue(ET.tostring(expected) == ET.tostring(ET.fromstring(updated.svg)))
            print('READABILITY_PASS same_census=1 claim_dy=10 unchanged_outside_panel_and_claim=1 svg=' + sha(updated.svg))
        if previous_format == 'loc-k/2':
            # Independent exact-tree oracle on the last accepted public image.
            # Only the historical footer (the last of 17 outlined panel groups)
            # may disappear; all 16 metric groups, claim, botanical geometry,
            # attributes and accessible metadata must compare byte-for-byte.
            from xml.etree import ElementTree as ET
            expected = ET.fromstring(artifact.svg)
            groups = [g for g in expected.iter('{http://www.w3.org/2000/svg}g')
                      if len(g) == 17 and g.get('fill') == '#1C1713']
            self.assertEqual(len(groups), 1)
            groups[0].remove(groups[0][-1])
            self.assertEqual(ET.tostring(expected), ET.tostring(ET.fromstring(updated.svg)))
            print('FOOTER_REMOVED_EXACT_TREE_PASS svg=' + sha(updated.svg))
        self.assertTrue(artifact.svg != updated.svg)
        self.assertEqual(run(updated.svg, updated_report), ('b'*40, 'REPLAY'))
        print('EDITORIAL_REFRESH_PASS svg=' + sha(updated.svg))
