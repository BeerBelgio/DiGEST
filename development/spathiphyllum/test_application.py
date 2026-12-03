"""FC04c: exercise only supported in-process commands on temporary works."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import application as A, guarded as G, preserved as P
from .test_foundation import WORK, PREVIEW, APPROVAL, sample


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.root = self.parent / 'work'
        self.root.mkdir(mode=0o700)
        self.path = self.root / 'dynamic-work.json'
        self.requests = []
        self.allowed = True
        def authorize(request):
            self.requests.append(request)
            return self.allowed
        self.app = A.Application(self.root, WORK, authorize=authorize)

    def act(self, action, expected, **payload):
        return self.app.dispatch(dict(action=action, expected=expected, payload=payload))

    def inspect(self, expected):
        return self.app.dispatch(dict(action='inspect', expected=expected))

    def prepare(self, expected=None, preview=PREVIEW):
        return self.act('prepare', expected, snapshot=sample(), preview_id=preview)

    def approved(self, expected=None, preview=PREVIEW):
        h = self.prepare(expected, preview)
        r = self.inspect(h)['pending']['receipt']
        h = self.act('review', h, receipt=r, approval_id=APPROVAL)
        return h, self.inspect(h)['pending']

    def confirmed(self):
        h, q = self.approved()
        return self.act('confirm', h, **q)

    def selection(self, expected):
        c = self.inspect(expected)['current']
        return dict(action='current', expected=expected,
                    **{k: v for k, v in c.items() if k != 'receipt'})

    def test_supported_flow_and_readonly_capture(self):
        h = self.confirmed()
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}
        view = self.app.dispatch(self.selection(h))
        self.assertEqual(P.sha(view.outlined_bytes), view.artifact_sha256)
        self.assertEqual(view.revision, 1)
        self.assertFalse(view.publication_authorized)
        self.assertEqual([r.action for r in self.requests], ['prepare', 'review', 'confirm'])
        self.assertTrue(all(r.work_id == WORK and r.target == str(self.path) for r in self.requests))
        self.assertEqual({p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}, before)

    def test_deny_unapproved_and_non_boolean(self):
        self.allowed = False
        with self.assertRaises(PermissionError):
            self.prepare()
        self.assertFalse(self.path.exists())
        self.allowed = 1
        with self.assertRaises(PermissionError):
            self.prepare()
        self.assertFalse(self.path.exists())

    def test_command_cannot_override_trusted_composition(self):
        for extra in ('root', 'target', 'work_id', 'authorize', 'fault'):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, 'SHAPE'):
                self.app.dispatch(dict(action='prepare', expected=None,
                                       payload=dict(snapshot=sample(), preview_id=PREVIEW), **{extra: 'x'}))
        for action in ('save', 'restore', '_write', 'replace', 'legacy', 'export'):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, 'ACTION'):
                self.act(action, None)
        self.assertEqual(self.requests, [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_stale_command_and_stale_delivery(self):
        h = self.confirmed()
        command = self.selection(h)
        new = self.prepare(h, '4' * 32)
        with self.assertRaisesRegex(ValueError, 'CAS'):
            self.app.dispatch(command)
        q = self.inspect(new)['pending']
        with self.assertRaisesRegex(ValueError, 'CAS'):
            self.act('discard', h, receipt=q['receipt'])
        self.assertEqual(self.app.dispatch(self.selection(new)).revision, 1)
        final = self.act('discard', new, receipt=q['receipt'])
        self.assertIsNone(self.inspect(final)['pending'])

    def test_reads_do_not_create_files(self):
        with self.assertRaises(FileNotFoundError):
            self.inspect('0' * 64)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_legacy_inventory_refused(self):
        h = self.confirmed()
        command = self.selection(h)
        legacy = self.root / 'live.json'
        legacy.write_bytes(b'legacy')
        with self.assertRaisesRegex(ValueError, 'WORK_INVENTORY'):
            self.app.dispatch(command)
        with self.assertRaisesRegex(ValueError, 'WORK_INVENTORY'):
            self.prepare(h, '4' * 32)
        self.assertEqual(legacy.read_bytes(), b'legacy')
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_root_rebinding_refused(self):
        h = self.confirmed()
        command = self.selection(h)
        old = self.parent / 'old'
        self.root.rename(old)
        self.root.mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, 'WORK_DIRECTORY'):
            self.app.dispatch(command)
        with self.assertRaisesRegex(ValueError, 'WORK_DIRECTORY'):
            self.prepare(h, '4' * 32)
        self.assertEqual(P.sha((old / self.path.name).read_bytes()), h)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_aliases_refused_on_read(self):
        h = self.confirmed()
        command = self.selection(h)
        outside = self.parent / 'other'
        self.path.rename(outside)
        self.path.symlink_to(outside)
        with self.assertRaises(OSError):
            self.app.dispatch(command)
        self.path.unlink()
        os.link(outside, self.path)
        with self.assertRaisesRegex(ValueError, 'FILE_TYPE'):
            self.app.dispatch(command)
        self.assertEqual(P.sha(outside.read_bytes()), h)

    def test_reopened_intent_still_blocks_current(self):
        h, q = self.approved()
        replace = G.replace_checked
        def faulted(*args, **kw):
            def fault(stage, index):
                if (stage, index) == ('after', 1):
                    raise OSError('synthetic')
            return replace(*args, **{**kw, 'fault': fault})
        with patch.object(G, 'replace_checked', side_effect=faulted):
            with self.assertRaises(G.UncertainCommit):
                self.act('confirm', h, **q)
        visible = P.sha(self.path.read_bytes())
        self.app = A.Application(self.root, WORK, authorize=lambda request: True)
        self.assertTrue(self.inspect(visible)['reconciliation_required'])
        with self.assertRaisesRegex(ValueError, 'CURRENT_HOLD'):
            self.app.dispatch(self.selection(visible))
        with self.assertRaisesRegex(ValueError, 'UNCERTAIN'):
            self.prepare(visible, '4' * 32)
        final = self.act('reconcile', visible, **q)
        self.assertEqual(self.app.dispatch(self.selection(final)).revision, 1)

    def test_wrong_work_and_changed_lock_permissions(self):
        h = self.confirmed()
        command = self.selection(h)
        wrong = A.Application(self.root, '8' * 32, authorize=lambda request: True)
        with self.assertRaisesRegex(ValueError, 'WORK_ID'):
            wrong.dispatch(command)
        lock = self.root / '.layout.lock'
        lock.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'FILE_TYPE'):
            self.app.dispatch(command)
        with self.assertRaisesRegex(ValueError, 'FILE_TYPE'):
            self.prepare(h, '4' * 32)
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_final_visible_fault_requires_explicit_reconcile(self):
        h, q = self.approved()
        replace = G.replace_checked
        def faulted(*args, **kw):
            def fault(stage, index):
                if (stage, index) == ('after', 2):
                    raise OSError('synthetic')
            return replace(*args, **{**kw, 'fault': fault})
        with patch.object(G, 'replace_checked', side_effect=faulted):
            with self.assertRaises(G.UncertainCommit):
                self.act('confirm', h, **q)
        raw = self.path.read_bytes()
        visible = P.sha(raw)
        self.assertIsNone(P.decode(raw)['intent'])
        self.assertTrue(self.inspect(visible)['reconciliation_required'])
        with self.assertRaises(G.UncertainCommit):
            self.app.dispatch(self.selection(visible))
        with self.assertRaises(G.UncertainCommit):
            self.prepare(visible, '4' * 32)
        self.allowed = False
        with self.assertRaises(PermissionError):
            self.act('reconcile', visible, **q)
        self.assertTrue(self.inspect(visible)['reconciliation_required'])
        self.allowed = True
        self.assertEqual(self.act('reconcile', visible, **q), visible)
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertFalse(self.inspect(visible)['reconciliation_required'])
        self.assertEqual(self.app.dispatch(self.selection(visible)).revision, 1)


if __name__ == '__main__':
    unittest.main()
