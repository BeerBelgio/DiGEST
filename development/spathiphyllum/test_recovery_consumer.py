import json
from pathlib import Path
import tempfile
import unittest

from memory import Blocked
from operational_snapshot import decode, parse
from snapshot_output import git
from snapshot_provider import encode, sha
from test_recovery_cycle import fixture_cycle, qualification_step
from .recovery_consumer import Accepted, receive
from .recovery_publisher import promote, REF, SVG


def seed_profile(work, target, artwork):
    git(work, 'init', '--bare')
    git(target, 'init', '--bare')
    git(work, 'read-tree', '--empty')
    for path, content in ((SVG, artwork), ('README.md', b'fixture\n'), ('ABOUT-GARDEN.md', b'fixture\n')):
        blob = git(work, 'hash-object', '-w', '--stdin', data=content).decode().strip()
        git(work, 'update-index', '--add', '--cacheinfo', '100644,' + blob + ',' + path)
    tree = git(work, 'write-tree').decode().strip()
    commit = git(work, 'commit-tree', tree, data=b'Fixture seed\n').decode().strip()
    git(work, 'push', '--porcelain', str(target), commit + ':' + REF)
    return commit


def forward_metadata(raw):
    doc = decode(raw, sha(raw))
    top = '2026-11-25T13:00:00Z'
    doc['cutoff'] = top
    for scope in doc['sources']:
        scope['cutoff'] = top
    doc['metrics']['RELEASES']['evidence_sha256'] = '8'*64
    return encode(doc)


class Consumer(unittest.TestCase):
    def setUp(self):
        self.seed = fixture_cycle(0)
        self.first, rows = qualification_step(1, self.seed)
        self.second, _ = qualification_step(2, self.seed, rows)
        self.calls = 0

    def counted(self, doc):
        self.calls += 1
        return ('<svg xmlns="http://www.w3.org/2000/svg"><desc>'+str(self.calls)+'</desc></svg>').encode(),

    def receive(self, raw, head, last=None):
        return receive(raw, sha(raw), head*40, last_good=last,
                       last_good_pin=last.pin if last else None, renderer=self.counted)

    def test_quality_transition_then_metadata_noop_and_replay(self):
        _, seed = self.receive(self.seed, 'a')
        status, first = self.receive(self.first, 'b', seed)
        self.assertEqual(status, 'RENDERED')
        status, second = self.receive(self.second, 'c', first)
        self.assertEqual(status, 'RENDERED')
        status, metadata = self.receive(forward_metadata(self.second), 'd', second)
        self.assertEqual(status, 'ARTISTIC_NOOP')
        self.assertEqual(metadata.svg, second.svg)
        evidence = json.loads(metadata.receipt)
        self.assertNotEqual(evidence['processed'], evidence['represented'])
        self.assertEqual(self.receive(forward_metadata(self.second), 'd', metadata), ('REPLAY', metadata))
        self.assertEqual(self.calls, 3)

    def test_qualitative_signal_drives_only_the_existing_project_input(self):
        from .recovery_consumer import artistic_input

        original = decode(self.second, sha(self.second))
        before = artistic_input(original)
        candidate = decode(forward_metadata(self.second), sha(forward_metadata(self.second)))
        target = candidate['projects'][0]['id']
        candidate['projects'][0]['collaboration'] = True
        altered = artistic_input(candidate)
        self.assertEqual(altered['panel'], before['panel'])
        self.assertEqual(altered['projects'], [(id, state, flag or id == target)
                                              for id, state, flag in before['projects']])
        _, baseline = self.receive(self.second, 'a')
        updated = encode(candidate)
        status, rendered = self.receive(updated, 'b', baseline)
        self.assertEqual(status, 'RENDERED')
        self.assertEqual(self.receive(updated, 'b', rendered), ('REPLAY', rendered))
        self.assertEqual(self.calls, 2)

    def test_stale_mismatched_pin_and_corrupt_svg(self):
        _, good = self.receive(self.first, 'b')
        with self.assertRaises(Blocked):
            self.receive(self.seed, 'a', good)
        with self.assertRaises(Blocked):
            receive(self.second, sha(self.second), 'c'*40, last_good=good, last_good_pin='7'*64)
        with self.assertRaisesRegex(Blocked, 'last-good integrity'):
            self.receive(self.second, 'c', Accepted(good.receipt, b'corrupt'))

    def test_conditional_publish_only_svg_pause_rollback_and_stale(self):
        _, good = self.receive(self.first, 'b')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work, target = root/'writer', root/'target'
            work.mkdir()
            target.mkdir()
            previous = b'<svg/>'
            seed = seed_profile(work, target, previous)
            for mode in ('paused-test', 'stopped-test'):
                self.assertEqual(promote(work, target, seed, sha(previous), good.svg, sha(good.svg),
                                         mode=mode), ('HELD', seed))
            flag, child = promote(work, target, seed, sha(previous), good.svg, sha(good.svg),
                                  mode='active-test')
            self.assertEqual(flag, 'PUBLISHED_SYNTHETIC')
            self.assertEqual(git(target, 'diff-tree', '-r', '--name-only', seed, child), (SVG+'\n').encode())
            self.assertEqual(promote(work, target, child, sha(good.svg), good.svg, sha(good.svg),
                                     mode='active-test'), ('SVG_NOOP', child))
            with self.assertRaisesRegex(Blocked, 'stale profile'):
                promote(work, target, seed, sha(previous), good.svg, sha(good.svg), mode='active-test')
            _, restored = promote(work, target, child, sha(good.svg), previous, sha(previous), mode='active-test')
            self.assertEqual(git(target, 'show', restored+':'+SVG), previous)
