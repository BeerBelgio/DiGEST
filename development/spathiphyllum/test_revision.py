"""Synthetic coordinated A+B admission, using original local font resources."""
import base64
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import application as A, guarded as G, preserved as P, revision as R
from . import test_panel as graphics
from .test_foundation import WORK, PREVIEW, APPROVAL, sample


class RevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        graphics.PanelTests.setUpClass()
        fixture = graphics.PanelTests()
        fixture.setUp()
        s = sample()
        s.update(history=fixture.old.copy(), represented=fixture.old.copy(),
                 candidates=fixture.new.copy(),
                 artifact=dict(kind='historical-outlined', data=base64.b64encode(fixture.raw).decode(),
                               sha256=P.sha(fixture.raw), bytes=len(fixture.raw)),
                 report=dict(state=P.digest(s['state']), artifact=P.sha(fixture.raw),
                             represented=P.digest(fixture.old)))
        cls.source = s

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / 'dynamic-work.json'
        self.grants = []
        self.allowed = True
        self.app = A.Application(self.root, WORK, authorize=self.authorize, core=graphics.CORE)
        h = self.act('prepare', None, snapshot=copy.deepcopy(self.source), preview_id=PREVIEW)
        r = self.inspect(h)['pending']['receipt']
        h = self.act('review', h, receipt=r, approval_id=APPROVAL)
        self.h1 = self.act('confirm', h, **self.inspect(h)['pending'])
        self.raw1 = self.path.read_bytes()
        self.record1 = P.decode(self.raw1)['current']
        self.grants.clear()

    def authorize(self, req):
        self.grants.append(req)
        return self.allowed

    def act(self, action, expected, **payload):
        return self.app.dispatch(dict(action=action, expected=expected, payload=payload))

    def inspect(self, expected):
        return self.app.dispatch(dict(action='inspect', expected=expected))

    def proposal(self):
        return self.app.dispatch(dict(action='propose_counter', expected=self.h1, preview_id='4'*32))

    def pending(self):
        return self.act('prepare_counter', self.h1, **self.proposal().payload())

    def approved(self):
        h = self.pending()
        r = self.inspect(h)['pending']['receipt']
        h = self.act('review', h, receipt=r, approval_id='5'*32)
        return h, self.inspect(h)['pending']

    def selection(self, h):
        c = self.inspect(h)['current']
        return self.app.dispatch(dict(action='current', expected=h,
                                      **{k:v for k,v in c.items() if k != 'receipt'}))

    def decoded(self):
        return R.decode(self.path.read_bytes(), core=graphics.CORE)

    def test_proposal_pure_and_exact(self):
        proposal = self.proposal()
        self.assertEqual(self.proposal(), proposal)
        self.assertEqual(self.raw1, self.path.read_bytes())
        self.assertEqual(self.grants, [])
        self.assertEqual(dict(proposal.represented), self.source['candidates'])
        self.assertEqual(P.sha(proposal.outlined_bytes), proposal.artifact_sha256)
        self.assertFalse(proposal.publication_authorized)

    def test_admission_one_coherent_revision(self):
        proposal = self.proposal()
        h = self.act('prepare_counter', self.h1, **proposal.payload())
        pending = self.decoded()
        self.assertEqual(pending['schema'], R.SCHEMA)
        self.assertEqual(pending['current'], self.record1)
        self.assertEqual(self.selection(h).outlined_bytes, base64.b64decode(self.source['artifact']['data']))
        q = pending['pending']
        h = self.act('review', h, receipt=q['receipt'], approval_id='5'*32)
        approved = self.inspect(h)['pending']
        self.assertEqual(self.selection(h).revision, 1)
        h2 = self.act('confirm', h, **approved)
        body = self.decoded()
        c = body['current']; s = c['snapshot']
        self.assertEqual((c['revision'], c['parent']), (2, P.record_hash(self.record1)))
        self.assertEqual(body['previous'], self.record1)
        self.assertIsNone(body['pending']); self.assertIsNone(body['intent'])
        for k in ('n', 'history', 'candidates', 'state', 'authority'):
            self.assertEqual(s[k], self.source[k])
        self.assertEqual(s['represented'], self.source['candidates'])
        view = self.selection(h2)
        self.assertEqual(view.outlined_bytes, proposal.outlined_bytes)
        self.assertEqual(dict(view.represented), self.source['candidates'])
        self.assertEqual([x.action for x in self.grants], ['prepare_counter', 'review', 'confirm'])
        self.assertEqual(self.grants[-1].result_sha256[-1], h2)
        self.assertFalse(view.publication_authorized)
        with self.assertRaises(ValueError):
            P.decode(self.path.read_bytes())

    def test_denial_and_wrong_bindings(self):
        proposal = self.proposal().payload()
        for k in ('source_snapshot_sha256','artifact_sha256','nonpanel_sha256'):
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.act('prepare_counter', self.h1, **{**proposal,k:'0'*64})
        for k in ('core','snapshot','candidates','svg'):
            with self.subTest(k=k), self.assertRaisesRegex(ValueError,'SHAPE'):
                self.act('prepare_counter', self.h1, **{**proposal,k:'x'})
        self.allowed = False
        with self.assertRaises(PermissionError):
            self.act('prepare_counter', self.h1, **proposal)
        self.assertEqual(self.path.read_bytes(), self.raw1)

    def test_discard_returns_exact_v1(self):
        h = self.pending()
        final = self.act('discard', h, receipt=self.inspect(h)['pending']['receipt'])
        self.assertEqual(final, self.h1)
        self.assertEqual(self.path.read_bytes(), self.raw1)

    def test_no_second_transition_or_legacy_prepare(self):
        h, q = self.approved()
        with self.assertRaisesRegex(ValueError,'COUNTER_CLOSED'):
            self.act('prepare', h, snapshot=self.source, preview_id='6'*32)
        h2 = self.act('confirm', h, **q)
        with self.assertRaisesRegex(ValueError,'COUNTER_CLOSED'):
            self.act('prepare', h2, snapshot=self.source, preview_id='6'*32)
        with self.assertRaises(ValueError):
            self.act('prepare_counter', h2, **dict(preview_id='6'*32,source_snapshot_sha256='0'*64,
                                                   artifact_sha256='0'*64,nonpanel_sha256='0'*64))
        with self.assertRaises(ValueError):
            self.app.dispatch(dict(action='propose_counter', expected=h2, preview_id='6'*32))

    def test_resealed_candidate_drift_rejected(self):
        h = self.pending(); original = self.decoded()
        for change in ('state','history','represented','artifact','authority','panel_proof'):
            b = copy.deepcopy(original); q = b['pending']; s = q['snapshot']
            if change == 'state': s['state'][0]['biomass'] += 1
            elif change in ('history','represented'): s[change]['BUILDS'] += 1
            elif change == 'artifact':
                raw = b'<svg/>'; s['artifact'].update(data=base64.b64encode(raw).decode(),bytes=len(raw),sha256=P.sha(raw))
            elif change == 'authority': s['authority']['plan'] = '8'*64
            else: s['panel_proof']['nonpanel_sha256'] = '8'*64
            s['report'] = dict(state=P.digest(s['state']),artifact=s['artifact']['sha256'],represented=P.digest(s['represented']))
            q['receipt'] = P.receipt_for(WORK,b['current'],s,2,'4'*32)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError,'COUNTER_CONTINUITY'):
                R.decode(P.seal(b),core=graphics.CORE)
        self.assertEqual(P.sha(self.path.read_bytes()), h)

    def test_v2_requires_core_and_v1_does_not(self):
        self.assertEqual(R.decode(self.raw1), P.decode(self.raw1))
        self.pending()
        with self.assertRaisesRegex(ValueError,'CORE_REQUIRED'):
            R.decode(self.path.read_bytes())

    def test_replay_and_cross_action_authority_rejected(self):
        payload = self.proposal().payload()
        h = self.act('prepare_counter', self.h1, **payload)
        permit = self.grants[-1]
        q = self.inspect(h)['pending']
        denied = A.Application(self.root, WORK, core=graphics.CORE, authorize=lambda r:r==permit)
        with self.assertRaises(PermissionError):
            denied.dispatch(dict(action='review',expected=h,payload=dict(receipt=q['receipt'],approval_id='5'*32)))
        with self.assertRaisesRegex(ValueError,'CAS'):
            self.act('prepare_counter', self.h1, **payload)
        self.assertEqual(P.sha(self.path.read_bytes()),h)

    def test_fault_reopen_and_reconcile(self):
        h,q = self.approved(); replace = G.replace_checked
        def fail(*args, **kw):
            def fault(stage,index):
                if (stage,index)==('after',1): raise OSError('synthetic')
            return replace(*args,**{**kw,'fault':fault})
        with patch.object(G,'replace_checked',side_effect=fail), self.assertRaises(G.UncertainCommit):
            self.act('confirm',h,**q)
        visible = P.sha(self.path.read_bytes())
        self.app = A.Application(self.root,WORK,authorize=self.authorize,core=graphics.CORE)
        self.assertTrue(self.inspect(visible)['reconciliation_required'])
        with self.assertRaisesRegex(ValueError,'CURRENT_HOLD'):
            self.selection(visible)
        self.allowed = False
        with self.assertRaises(PermissionError):
            self.act('reconcile',visible,**q)
        self.allowed = True
        final = self.act('reconcile',visible,**q)
        self.assertEqual(self.selection(final).revision,2)
        self.assertEqual(self.decoded()['previous'],self.record1)

    def test_restore_v1_into_isolated_target_after_v2(self):
        h,q = self.approved(); final = self.act('confirm',h,**q)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.assertEqual(G.apply(root,WORK,'restore',None,self.raw1,authorize=self.authorize),self.h1)
            self.assertEqual((root/self.path.name).read_bytes(),self.raw1)
        self.assertEqual(P.sha(self.path.read_bytes()),final)
        self.assertEqual(self.selection(final).revision,2)


if __name__ == '__main__':
    unittest.main()
