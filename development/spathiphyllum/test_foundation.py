"""Synthetic only. No external files, renderer, or production authorizer."""
import base64
import copy
import multiprocessing
import os
from pathlib import Path
import tempfile
import unittest

from . import guarded as G, preserved as P

WORK, PREVIEW, APPROVAL = '1' * 32, '2' * 32, '3' * 32


def sample():
    rows = [dict(pid=i, namespace='synthetic-%d' % i, phase='p', evidence_peak=i,
                 cycle_peak=i, biomass=i, maturity=i, quality='UNKNOWN', anchor=[i, 0], geometry=[i, 1]) for i in range(9)]
    history = {k: 12 for k in P.LABELS}
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 530"><path d="M0 0Z"/></svg>'
    return dict(schema='preserved-n9/1', n=9, state=rows, scope='PRESERVE_R1b', history=history.copy(),
                represented=history.copy(), candidates={k: 14 for k in history},
                authority={k: P.sha(('synthetic-' + k).encode()) for k in 'decision plan crosswalk r1b ag04 b2 coverage rollback'.split()},
                artifact=dict(kind='historical-outlined', bytes=len(svg), sha256=P.sha(svg), data=base64.b64encode(svg).decode()),
                report=dict(state=P.digest(rows), artifact=P.sha(svg), represented=P.digest(history)))


def race(root, expected, payload, queue):
    try:
        queue.put(G.apply(root, WORK, 'prepare', expected, payload, authorize=lambda r: True))
    except ValueError as exc:
        queue.put(str(exc))


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.path = self.root / 'dynamic-work.json'
        self.snapshot = sample()
        self.requests = []

    def grant(self, request):
        self.requests.append(request)
        return True

    def act(self, action, expected, payload, **kw):
        return G.apply(self.root, WORK, action, expected, payload, authorize=kw.pop('authorize', self.grant), **kw)

    def body(self):
        return P.decode(self.path.read_bytes())

    def prepare(self, expected=None, preview=PREVIEW):
        h = self.act('prepare', expected, dict(snapshot=self.snapshot, preview_id=preview))
        return h, self.body()['pending']['receipt']

    def reviewed(self, expected=None, preview=PREVIEW):
        h, receipt = self.prepare(expected, preview)
        h = self.act('review', h, dict(receipt=receipt, approval_id=APPROVAL))
        return h, dict(receipt=receipt, approval=self.body()['pending']['approval'])

    def confirmed(self):
        h, payload = self.reviewed()
        return self.act('confirm', h, payload)

    def test_default_deny_and_no_raw_save(self):
        with self.assertRaises(PermissionError):
            G.apply(self.root, WORK, 'prepare', None, dict(snapshot=self.snapshot, preview_id=PREVIEW))
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse(hasattr(G, 'save'))
        with self.assertRaisesRegex(ValueError, 'ACTION'):
            self.act('save', None, {})
        self.assertFalse(self.path.exists())

    def test_denial_no_journal(self):
        with self.assertRaises(PermissionError):
            self.act('prepare', None, dict(snapshot=self.snapshot, preview_id=PREVIEW), authorize=lambda r: False)
        self.assertFalse(self.path.exists())

    def test_request_bound(self):
        h, r = self.prepare()
        grant = self.requests[-1]
        self.assertEqual((grant.action, grant.target, grant.expected, grant.work_id), ('prepare', str(self.path), None, WORK))
        self.assertEqual(grant.result_sha256, (h,))
        self.assertEqual(grant.payload_sha256, P.digest(dict(snapshot=self.snapshot, preview_id=PREVIEW)))
        with self.assertRaises(PermissionError):
            self.act('review', h, dict(receipt=r, approval_id=APPROVAL), authorize=lambda req: req == grant)
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_stale_approval_cannot_be_erased(self):
        h0, r = self.prepare()
        h1 = self.act('review', h0, dict(receipt=r, approval_id=APPROVAL))
        approved = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'CAS'):
            self.act('discard', h0, dict(receipt=r))
        with self.assertRaisesRegex(ValueError, 'RESTORE_TARGET'):
            self.act('restore', h1, approved)
        self.assertEqual(self.path.read_bytes(), approved)

    def test_pending_approval_confirm_and_lineage(self):
        h1 = self.confirmed()
        old = self.body()['current']
        h, payload = self.reviewed(h1, '4' * 32)
        h2 = self.act('confirm', h, payload)
        body = self.body()
        self.assertEqual(body['current']['revision'], 2)
        self.assertEqual(body['current']['parent'], P.record_hash(old))
        self.assertEqual(body['previous'], old)
        self.assertEqual(body['current']['snapshot'], self.snapshot)
        self.assertEqual(P.sha(self.path.read_bytes()), h2)
        self.assertIsNone(body['pending'])
        self.assertIsNone(body['intent'])
        self.assertEqual(len(self.requests[-1].result_sha256), 3)

    def test_wrong_approval(self):
        h, payload = self.reviewed()
        bad = copy.deepcopy(payload)
        bad['approval']['approval_id'] = '8' * 32
        with self.assertRaisesRegex(ValueError, 'CONFIRM'):
            self.act('confirm', h, bad)
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_snapshot_drift(self):
        h = self.confirmed()
        self.snapshot['represented']['BUILDS'] += 1
        self.snapshot['report']['represented'] = P.digest(self.snapshot['represented'])
        with self.assertRaisesRegex(ValueError, 'PANEL'):
            self.prepare(h, '4' * 32)
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_corrupt_and_wrong_work(self):
        h = self.confirmed()
        with self.assertRaisesRegex(ValueError, 'WORK_ID'):
            G.apply(self.root, '8' * 32, 'prepare', h, {}, authorize=self.grant)
        bad = self.body()
        bad['current']['snapshot']['report']['state'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'REPORT_LINK'):
            P.decode(P.seal(bad))
        with self.assertRaisesRegex(ValueError, 'DUPLICATE_KEY'):
            P.decode(b'{"body":{},"body":{}}')

    def test_isolated_restore(self):
        h = self.confirmed()
        raw = self.path.read_bytes()
        with tempfile.TemporaryDirectory() as target:
            root = Path(target).resolve()
            self.assertEqual(G.apply(root, WORK, 'restore', None, raw, authorize=self.grant), h)
            self.assertEqual((root / self.path.name).read_bytes(), raw)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_symlink_and_hardlink_rejected(self):
        h = self.confirmed()
        raw = self.path.read_bytes()
        with tempfile.TemporaryDirectory() as target:
            outside = Path(target) / 'other'
            outside.write_bytes(raw)
            outside.chmod(0o600)
            self.path.unlink()
            self.path.symlink_to(outside)
            with self.assertRaises(OSError):
                self.prepare(h, '4' * 32)
            self.path.unlink()
            os.link(outside, self.path)
            with self.assertRaisesRegex(ValueError, 'FILE_TYPE'):
                self.prepare(h, '4' * 32)
            self.assertEqual(outside.read_bytes(), raw)

    def test_staged_bytes_and_cas(self):
        h, r = self.prepare()
        def damage(stage, index):
            if stage == 'before':
                next(self.root.glob('.digest-stage-*')).write_bytes(b'damaged')
        with self.assertRaisesRegex(ValueError, 'STAGED_BYTES'):
            self.act('review', h, dict(receipt=r, approval_id=APPROVAL), fault=damage)
        self.assertEqual(P.sha(self.path.read_bytes()), h)
        self.assertEqual(list(self.root.glob('.digest-stage-*')), [])

    def test_fault_before_first_replace(self):
        h, payload = self.reviewed()
        def fault(stage, index):
            if (stage, index) == ('before', 0):
                raise OSError('synthetic')
        with self.assertRaises(OSError) as exc:
            self.act('confirm', h, payload, fault=fault)
        self.assertNotIsInstance(exc.exception, G.UncertainCommit)
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_fault_after_intent_then_explicit_reconcile(self):
        h, payload = self.reviewed()
        def fault(stage, index):
            if (stage, index) == ('after', 0):
                raise OSError('synthetic')
        with self.assertRaises(G.UncertainCommit):
            self.act('confirm', h, payload, fault=fault)
        pending = self.body()
        self.assertIsNotNone(pending['intent'])
        h = P.sha(self.path.read_bytes())
        with self.assertRaisesRegex(ValueError, 'UNCERTAIN'):
            self.act('confirm', h, payload)
        with self.assertRaises(PermissionError):
            self.act('reconcile', h, payload, authorize=lambda r: False)
        self.act('reconcile', h, payload)
        self.assertIsNone(self.body()['intent'])
        self.assertEqual(self.body()['pending'], pending['pending'])

    def test_fault_after_commit_then_explicit_reconcile(self):
        h, payload = self.reviewed()
        def fault(stage, index):
            if (stage, index) == ('after', 1):
                raise OSError('synthetic')
        with self.assertRaises(G.UncertainCommit):
            self.act('confirm', h, payload, fault=fault)
        body = self.body()
        self.assertIsNotNone(body['current'])
        self.assertIsNotNone(body['intent'])
        h = P.sha(self.path.read_bytes())
        self.act('reconcile', h, payload)
        self.assertEqual(self.body()['current'], body['current'])
        self.assertIsNone(self.body()['intent'])

    def test_fault_after_final_replace_explicit_durability_check(self):
        h, payload = self.reviewed()
        def fault(stage, index):
            if (stage, index) == ('after', 2):
                raise OSError('synthetic')
        with self.assertRaises(G.UncertainCommit):
            self.act('confirm', h, payload, fault=fault)
        raw = self.path.read_bytes()
        self.assertIsNone(self.body()['intent'])
        h = P.sha(raw)
        self.assertEqual(self.act('reconcile', h, payload), h)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_process_cas(self):
        h = self.confirmed()
        ctx = multiprocessing.get_context('spawn')
        q = ctx.Queue()
        payload = dict(snapshot=self.snapshot, preview_id='4' * 32)
        workers = [ctx.Process(target=race, args=(self.root, h, payload, q)) for _ in range(2)]
        for p in workers:
            p.start()
        try:
            results = [q.get(timeout=10) for _ in workers]
            self.assertIn('CAS', results)
            self.assertIn(P.sha(self.path.read_bytes()), results)
        finally:
            for p in workers:
                p.join(5)
                if p.is_alive():
                    p.terminate()
                    p.join()
            q.close()
        self.assertTrue(all(p.exitcode == 0 for p in workers))


if __name__ == '__main__':
    unittest.main()
