"""FC07 tests use temporary directories and the FC06 invented work only."""
import base64
from pathlib import Path
import tempfile
import unittest

from . import github_runtime as R
from . import authority, preserved as P


class RunnerHandoffTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'work'
        self.root.mkdir(mode=0o700)
        self.first = R.advance(self.root, revision=1, parent=None)
        self.seed = R.checkpoint(self.root, 1)
        self.parent = P.record_hash(R.expect_current(self.root, 1)[1])

    def new_vm(self):
        # Keep the prior VM intact, outside the new runner's fixed work path.
        self.root.rename(self.root.with_name('vm-' + str(len(list(self.root.parent.iterdir())))))

    def test_round_trip_and_read_only_rollback(self):
        self.new_vm()
        R.restore(self.root, self.seed, P.sha(self.seed), 1)
        h = R.advance(self.root, revision=2, parent=self.parent)
        result = R.checkpoint(self.root, 2)
        self.assertEqual(h, R.advance(self.root, revision=2, parent=self.parent))
        self.assertEqual(result, R.checkpoint(self.root, 2))
        self.new_vm()
        R.verify(self.root, result, P.sha(result), self.seed, P.sha(self.seed))
        self.assertEqual(result, R.checkpoint(self.root, 2))

    def test_wrong_digest_or_revision_before_creation(self):
        self.new_vm()
        for pin, rev in [('0' * 64, 1), (P.sha(self.seed), 2)]:
            with self.assertRaises(ValueError):
                R.restore(self.root, self.seed, pin, rev)
            self.assertFalse(self.root.exists())

    def test_restore_refuses_existing_target_and_rebinding(self):
        with self.assertRaises(FileExistsError):
            R.restore(self.root, self.seed, P.sha(self.seed), 1)
        with self.assertRaisesRegex(ValueError, 'AUTHORITY_WORK'):
            R.restore(self.root.with_name('different'), self.seed, P.sha(self.seed), 1)
        self.assertEqual(self.seed, R.checkpoint(self.root, 1))

    def test_authority_cannot_be_omitted_or_rewound(self):
        doc = P.strict(self.seed)
        ledger = doc['files'].pop(authority.NAME)
        missing = P.canon(doc)
        with self.assertRaisesRegex(ValueError, 'SHAPE'):
            R.unpack(missing, P.sha(missing), 1)
        R.advance(self.root, revision=2, parent=self.parent)
        doc = P.strict(R.checkpoint(self.root, 2))
        doc['files'][authority.NAME] = ledger
        mixed = P.canon(doc)
        self.new_vm()
        with self.assertRaisesRegex(ValueError, 'AUTHORITY_DIVERGENCE'):
            R.restore(self.root, mixed, P.sha(mixed), 2)

    def test_rebound_spent_id_across_revisions(self):
        R.advance(self.root, revision=2, parent=self.parent)
        envelope = P.strict(R.checkpoint(self.root, 2))
        files = envelope['files']
        ledger = P.strict(base64.b64decode(files[authority.NAME]))['body']
        ledger['spent'][R.permit_id(1, 'confirm')] = '0' * 64
        files[authority.NAME] = base64.b64encode(P.seal(ledger)).decode()
        altered = P.canon(envelope)
        self.new_vm()
        with self.assertRaisesRegex(ValueError, 'PERMIT_CONTINUITY'):
            R.verify(self.root, altered, P.sha(altered), self.seed, P.sha(self.seed))

    def test_spent_permit_cas_and_parent(self):
        params = dict(snapshot=R.sample(), preview_id='3' * 32)
        with self.assertRaisesRegex(PermissionError, 'PERMIT_SPENT'):
            R.command(self.root, 1, 'prepare', self.first, **params)
        with self.assertRaisesRegex(ValueError, 'CAS'):
            R.command(self.root, 2, 'prepare', '0' * 64, **params)
        with self.assertRaisesRegex(ValueError, 'PARENT'):
            R.advance(self.root, revision=2, parent='0' * 64)
        self.assertEqual(self.seed, R.checkpoint(self.root, 1))

    def test_unconfirmed_work_cannot_leave_runner(self):
        R.command(self.root, 2, 'prepare', self.first, snapshot=R.sample(), preview_id='3' * 32)
        with self.assertRaisesRegex(ValueError, 'FIXTURE_CURRENT'):
            R.checkpoint(self.root, 1)
