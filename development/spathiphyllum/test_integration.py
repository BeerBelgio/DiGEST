"""Synthetic application-seam regressions. No legacy writer or real input."""
import tempfile
import unittest
from pathlib import Path

from . import current, guarded as G, preserved as P
from .test_foundation import WORK, PREVIEW, APPROVAL, sample


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / 'dynamic-work.json'
        self.snapshot = sample()
        self.grants = []

    def act(self, action, expected, payload, **kw):
        def grant(request):
            self.grants.append(request)
            return True
        return G.apply(self.root, WORK, action, expected, payload,
                       authorize=grant, **kw)

    def body(self):
        return P.decode(self.path.read_bytes())

    def reviewed(self, expected=None, preview=PREVIEW):
        h = self.act('prepare', expected, dict(snapshot=self.snapshot, preview_id=preview))
        receipt = self.body()['pending']['receipt']
        h = self.act('review', h, dict(receipt=receipt, approval_id=APPROVAL))
        return h, dict(receipt=receipt, approval=self.body()['pending']['approval'])

    def bindings(self, raw, record):
        s = record['snapshot']
        return dict(expected=P.sha(raw), work_id=WORK, revision=record['receipt']['revision'],
                    receipt_sha256=P.digest(record['receipt']), artifact_sha256=s['artifact']['sha256'],
                    state_sha256=P.digest(s['state']), represented_sha256=P.digest(s['represented']))

    def select_record(self, raw, record):
        return current.select(raw, **self.bindings(raw, record))

    def confirmed(self):
        h, payload = self.reviewed()
        self.act('confirm', h, payload)
        return self.path.read_bytes()

    def test_exact_current_bytes_and_no_writes(self):
        raw = self.confirmed()
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        view = self.select_record(raw, self.body()['current'])
        self.assertEqual(P.sha(view.outlined_bytes), view.artifact_sha256)
        self.assertEqual(dict(view.represented), self.snapshot['history'])
        self.assertFalse(view.publication_authorized)
        self.assertEqual(view.revision, 1)
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir()}, before)

    def test_unconfirmed_rejected(self):
        self.reviewed()
        raw = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'CURRENT_HOLD'):
            self.select_record(raw, self.body()['pending'])

    def test_pending_not_selected(self):
        old = self.confirmed()
        self.reviewed(P.sha(old), '4' * 32)
        raw = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'SELECTION_BINDING'):
            self.select_record(raw, self.body()['pending'])
        self.assertEqual(self.select_record(raw, self.body()['current']).revision, 1)

    def test_previous_not_selected_and_old_digest_rejected(self):
        old = self.confirmed()
        h, payload = self.reviewed(P.sha(old), '4' * 32)
        self.act('confirm', h, payload)
        raw = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'SELECTION_BINDING'):
            self.select_record(raw, self.body()['previous'])
        with self.assertRaisesRegex(ValueError, 'CAS'):
            current.select(raw, **self.bindings(old, P.decode(old)['current']))

    def test_every_binding_checked(self):
        raw = self.confirmed()
        bindings = self.bindings(raw, self.body()['current'])
        for key in ('expected', 'work_id', 'revision', 'receipt_sha256',
                    'artifact_sha256', 'state_sha256', 'represented_sha256'):
            with self.subTest(key=key):
                bad = dict(bindings)
                bad[key] = 2 if key == 'revision' else '9' * len(bad[key])
                with self.assertRaises(ValueError):
                    current.select(raw, **bad)

    def test_intent_blocks_selection(self):
        old = self.confirmed()
        h, payload = self.reviewed(P.sha(old), '4' * 32)
        def fault(stage, index):
            if (stage, index) == ('after', 1):
                raise OSError('synthetic')
        with self.assertRaises(G.UncertainCommit):
            self.act('confirm', h, payload, fault=fault)
        raw = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'CURRENT_HOLD'):
            self.select_record(raw, self.body()['current'])
        self.act('reconcile', P.sha(raw), payload)
        self.assertEqual(self.select_record(self.path.read_bytes(), self.body()['current']).revision, 2)


if __name__ == '__main__':
    unittest.main()
