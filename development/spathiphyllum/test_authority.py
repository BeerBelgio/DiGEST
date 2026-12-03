"""Synthetic durable admission/restart qualification. No production issuer."""
import multiprocessing
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import application as A, authority as D, guarded as G, preserved as P
from .test_foundation import WORK, PREVIEW, APPROVAL, sample


def crash_confirm(root, expected, payload):
    def fault(stage, index):
        if (stage, index) == ('after', 2):
            os._exit(73)
    G.apply(root, WORK, 'confirm', expected, payload, managed=True,
            authorize=lambda req: D.Permit('f'*32, req), fault=fault)


class AuthorityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / 'dynamic-work.json'
        self.meta = self.root / D.NAME
        self.n = 0
        self.grants = []
        self.enroll()
        self.app = self.open()

    def issue(self, req):
        self.n += 1
        permit = D.Permit(f'{self.n:032x}', req)
        self.grants.append(permit)
        return permit

    def enroll(self):
        return G.apply(self.root, WORK, 'enroll', None, {}, managed=True, authorize=self.issue)

    def open(self, authorize=None):
        return A.Application(self.root, WORK, managed=True, authorize=authorize or self.issue)

    def act(self, action, expected, **payload):
        return self.app.dispatch(dict(action=action, expected=expected, payload=payload))

    def inspect(self, expected):
        return self.app.dispatch(dict(action='inspect', expected=expected))

    def status(self, expected):
        return self.app.dispatch(dict(action='authority_status', expected=expected))

    def selection(self, expected):
        c = self.inspect(expected)['current']
        return self.app.dispatch(dict(action='current', expected=expected,
                                      **{k:v for k,v in c.items() if k != 'receipt'}))

    def prepare(self, expected=None, preview=PREVIEW):
        return self.act('prepare', expected, snapshot=sample(), preview_id=preview)

    def reviewed(self, expected=None, preview=PREVIEW):
        h = self.prepare(expected, preview)
        h = self.act('review', h, receipt=self.inspect(h)['pending']['receipt'], approval_id=APPROVAL)
        return h, self.inspect(h)['pending']

    def confirmed(self):
        h,q = self.reviewed()
        return self.act('confirm', h, **q)

    def recover(self, expected):
        return self.act('recover_ack', expected, ticket_sha256=self.status(expected)['ticket_sha256'])

    def test_exact_enrollment_and_legacy_refused(self):
        self.assertEqual(self.status(None)['spent'], 1)
        with self.assertRaisesRegex(ValueError, 'ALREADY_ENROLLED'):
            self.enroll()
        with self.assertRaisesRegex(ValueError, 'WORK_INVENTORY'):
            A.Application(self.root, WORK, authorize=lambda r:True)
        with self.assertRaisesRegex(ValueError, 'WORK_INVENTORY'):
            G.apply(self.root, WORK, 'prepare', None, dict(snapshot=sample(),preview_id=PREVIEW), authorize=lambda r:True)
        self.assertFalse(self.path.exists())

    def test_missing_or_corrupted_metadata_denied(self):
        h = self.confirmed()
        raw = self.meta.read_bytes()
        self.meta.unlink()
        with self.assertRaisesRegex(ValueError, 'AUTHORITY_REQUIRED'):
            self.selection(h)
        self.meta.write_bytes(b'{}'); self.meta.chmod(0o600)
        with self.assertRaises(ValueError):
            self.prepare(h, '4'*32)
        self.meta.write_bytes(raw)
        self.assertEqual(self.selection(h).revision, 1)

    def test_boolean_and_wrong_plan_not_permits(self):
        self.app = self.open(lambda req: True)
        with self.assertRaisesRegex(PermissionError,'EXACT_PERMIT_REQUIRED'):
            self.prepare()
        self.app = self.open(lambda req: D.Permit('9'*32,self.grants[0].request))
        with self.assertRaisesRegex(PermissionError,'EXACT_PERMIT_REQUIRED'):
            self.prepare()
        self.assertEqual(self.status(None)['spent'],1)
        self.assertFalse(self.path.exists())

    def test_spent_survives_byte_identical_discard_and_reopen(self):
        h1 = self.confirmed(); original = self.path.read_bytes()
        h = self.prepare(h1, '4'*32); permit = self.grants[-1]
        final = self.act('discard',h,receipt=self.inspect(h)['pending']['receipt'])
        self.assertEqual(final,h1); self.assertEqual(self.path.read_bytes(),original)
        self.app = self.open(lambda req: permit)
        with self.assertRaisesRegex(PermissionError,'PERMIT_SPENT'):
            self.prepare(h1,'4'*32)
        self.app = self.open(lambda req: D.Permit(permit.id,req))
        with self.assertRaisesRegex(PermissionError,'PERMIT_SPENT'):
            self.prepare(h1,'5'*32)
        self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(self.status(h1)['spent'],6)

    def test_before_first_write_holds_even_empty_work(self):
        def fault(stage,index):
            if stage == 'before': raise OSError('synthetic')
        with self.assertRaises(G.UncertainCommit):
            G.apply(self.root,WORK,'prepare',None,dict(snapshot=sample(),preview_id=PREVIEW),
                    managed=True,authorize=self.issue,fault=fault)
        permit = self.grants[-1]
        self.app = self.open()
        self.assertFalse(self.path.exists()); self.assertTrue(self.status(None)['pending'])
        with self.assertRaisesRegex(ValueError,'AUTHORITY_HOLD'):
            self.prepare()
        self.assertIsNone(self.recover(None))
        self.app = self.open(lambda req: permit)
        with self.assertRaisesRegex(PermissionError,'PERMIT_SPENT'):
            self.prepare()

    def test_process_exit_after_final_replace_holds_current(self):
        h,q = self.reviewed()
        ctx = multiprocessing.get_context('spawn')
        p = ctx.Process(target=crash_confirm,args=(self.root,h,q))
        p.start(); p.join(15)
        if p.is_alive(): p.terminate(); p.join(); self.fail('child timeout')
        self.assertEqual(p.exitcode,73)
        raw = self.path.read_bytes(); visible = P.sha(raw)
        self.assertIsNone(P.decode(raw)['intent'])
        self.app = self.open()
        status = self.status(visible)
        self.assertTrue(status['pending']); self.assertFalse(status['intent'])
        self.assertTrue(self.inspect(visible)['reconciliation_required'])
        with self.assertRaisesRegex(ValueError,'AUTHORITY_HOLD'):
            self.selection(visible)
        with self.assertRaisesRegex(ValueError,'RECOVERY_BINDING'):
            self.act('recover_ack',visible,ticket_sha256='0'*64)
        self.app = self.open(lambda req:False)
        with self.assertRaises(PermissionError): self.recover(visible)
        self.app = self.open()
        self.assertEqual(self.recover(visible),visible)
        self.assertEqual(self.path.read_bytes(),raw)
        self.assertEqual(self.selection(visible).revision,1)
        self.assertFalse(self.status(visible)['pending'])

    def test_intermediate_intent_needs_separate_reconcile(self):
        h,q = self.reviewed()
        def fault(stage,index):
            if (stage,index)==('after',1): raise OSError('synthetic')
        with self.assertRaises(G.UncertainCommit):
            G.apply(self.root,WORK,'confirm',h,q,managed=True,authorize=self.issue,fault=fault)
        visible=P.sha(self.path.read_bytes()); self.app=self.open()
        self.assertTrue(self.status(visible)['intent'])
        self.recover(visible)
        with self.assertRaisesRegex(ValueError,'CURRENT_HOLD'):
            self.selection(visible)
        final=self.act('reconcile',visible,**q)
        self.assertEqual(self.selection(final).revision,1)
        self.assertEqual([x.request.action for x in self.grants[-2:]],['recover_ack','reconcile'])

    def test_final_metadata_ack_failure_requires_explicit_recovery(self):
        h,q=self.reviewed(); original=D._save
        def fail(root,work,previous,body):
            if body['pending'] is None: raise OSError('synthetic acknowledgment failure')
            return original(root,work,previous,body)
        with patch.object(D,'_save',side_effect=fail), self.assertRaises(G.UncertainCommit):
            self.act('confirm',h,**q)
        visible=P.sha(self.path.read_bytes()); self.app=self.open()
        self.assertTrue(self.status(visible)['pending'])
        self.recover(visible); self.assertEqual(self.selection(visible).revision,1)

    def test_unknown_visible_digest_fails_closed(self):
        h=self.confirmed(); raw=self.path.read_bytes()
        # Simulate unsupported external drift, not an exposed mutation API.
        self.path.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'AUTHORITY_DIVERGENCE'):
            self.status(P.sha(b'{}'))
        self.path.write_bytes(raw)
        self.assertEqual(self.status(h)['acknowledged'],h)

    def test_metadata_alias_rejected(self):
        h=self.confirmed(); raw=self.meta.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            outside=Path(tmp)/'outside'; outside.write_bytes(raw); outside.chmod(0o600)
            self.meta.unlink(); self.meta.symlink_to(outside)
            with self.assertRaises(OSError): self.status(h)
            self.meta.unlink(); os.link(outside,self.meta)
            with self.assertRaisesRegex(ValueError,'AUTHORITY_FILE'): self.status(h)
            self.assertEqual(outside.read_bytes(),raw)

    def test_enroll_existing_confirmed_v1_without_rewrite(self):
        h = self.confirmed(); raw = self.path.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            G.apply(root, WORK, 'restore', None, raw, authorize=lambda r: True)
            before = (root / self.path.name).stat().st_mtime_ns
            self.assertEqual(G.apply(root, WORK, 'enroll', h, {}, managed=True,
                                     authorize=self.issue), h)
            self.assertEqual((root / self.path.name).read_bytes(), raw)
            self.assertEqual((root / self.path.name).stat().st_mtime_ns, before)
            with self.assertRaisesRegex(ValueError,'CAS'):
                G.apply(root, WORK, 'enroll', '0'*64, {}, managed=True, authorize=self.issue)

    def test_copied_metadata_bound_to_original_target(self):
        h = self.confirmed()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            G.apply(root,WORK,'restore',None,self.path.read_bytes(),authorize=lambda r:True)
            meta = root / D.NAME; meta.write_bytes(self.meta.read_bytes()); meta.chmod(0o600)
            app = A.Application(root,WORK,authorize=self.issue,managed=True)
            with self.assertRaisesRegex(ValueError,'AUTHORITY_WORK'):
                app.dispatch(dict(action='authority_status',expected=h))

    def test_final_ack_visible_but_exception_requires_fresh_ack(self):
        h,q=self.reviewed(); original=D._save
        def fail(root,work,previous,body):
            original(root,work,previous,body)
            if body['pending'] is None: raise G.UncertainCommit('synthetic final metadata ack')
        with patch.object(D,'_save',side_effect=fail), self.assertRaises(G.UncertainCommit):
            self.act('confirm',h,**q)
        visible=P.sha(self.path.read_bytes()); raw=self.path.read_bytes()
        self.assertFalse(self.status(visible)['pending'])
        with self.assertRaises(G.UncertainCommit): self.selection(visible)
        # Journal was fsynced before final metadata replace; the visible stable
        # ledger is safe on restart, but this uncertain instance needs fresh ack.
        reopened=self.open(); self.assertEqual(reopened.dispatch(dict(action='inspect',expected=visible))['current']['revision'],1)
        self.recover(visible); self.assertEqual(self.path.read_bytes(),raw)
        self.assertEqual(self.selection(visible).revision,1)

    def test_managed_counter_panel_and_spent_after_discard(self):
        from . import test_revision as graphics
        graphics.RevisionTests.setUpClass()
        source = graphics.RevisionTests.source
        self.app = A.Application(self.root,WORK,authorize=self.issue,managed=True,
                                 core=graphics.graphics.CORE)
        h = self.act('prepare',None,snapshot=source,preview_id=PREVIEW)
        h = self.act('review',h,receipt=self.inspect(h)['pending']['receipt'],approval_id=APPROVAL)
        h1 = self.act('confirm',h,**self.inspect(h)['pending']); raw1=self.path.read_bytes()
        prop=self.app.dispatch(dict(action='propose_counter',expected=h1,preview_id='4'*32))
        h=self.act('prepare_counter',h1,**prop.payload()); spent=self.grants[-1]
        self.assertEqual(self.act('discard',h,receipt=self.inspect(h)['pending']['receipt']),h1)
        self.assertEqual(self.path.read_bytes(),raw1)
        self.app=A.Application(self.root,WORK,authorize=lambda req:spent,managed=True,
                               core=graphics.graphics.CORE)
        with self.assertRaisesRegex(PermissionError,'PERMIT_SPENT'):
            self.act('prepare_counter',h1,**prop.payload())
        self.app=A.Application(self.root,WORK,authorize=self.issue,managed=True,
                               core=graphics.graphics.CORE)
        h=self.act('prepare_counter',h1,**prop.payload())
        h=self.act('review',h,receipt=self.inspect(h)['pending']['receipt'],approval_id='5'*32)
        h2=self.act('confirm',h,**self.inspect(h)['pending'])
        self.assertEqual(self.selection(h2).outlined_bytes,prop.outlined_bytes)
        self.assertEqual(self.status(h2)['acknowledged'],h2)
        self.assertFalse(self.status(h2)['pending'])


if __name__ == '__main__':
    unittest.main()
