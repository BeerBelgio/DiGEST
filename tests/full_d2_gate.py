"""Explicit native D2 gate, NOT part of the ordinary offline unit suite.
Requires exact complete D1 checkout with previously approved dependencies/fonts.
"""
import unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l
from test_digest_live import S0, SR, EVIDENCE, stage, review, rev, prepare

S50 = (EVIDENCE/'studio37-t50.json').read_bytes()
INITIAL = '3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666'
T50 = 'debdc1ce3e43db6cb482e53d980750a8e756de8f341c6fe1180257c0efd6425f'
RETAINED = 'c665e2a8da6b32a8ec7c48cf445e41048050c7215dd53416e65678f2ca4d9a9d'


class FullD2Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d.verify_runtime()

    def commit(self,w,data,svg_sha=None,state_sha=None):
        p,a=prepare(w,data)
        with patch.object(d,'preview',side_effect=AssertionError('commit must not rerender')) as render:
            c=w.confirm(**a)
            self.assertEqual(c,w.confirm(**a));render.assert_not_called()
        self.assertEqual(c['svg'],p['svg']);self.assertEqual(c['state'],p['state'])
        self.assertEqual(c['commit_receipt']['svg_sha256'],d.digest(c['svg']))
        self.assertEqual(c['commit_receipt']['state_sha256'],d.digest(d.canonical(c['state'])))
        if svg_sha is not None:self.assertEqual(d.digest(c['svg']),svg_sha)
        if state_sha is not None:self.assertEqual(d.digest(d.canonical(c['state'])),state_sha)
        return c

    def test_confirmed_lineage_and_seek(self):
        w=l.LiveWork();c=self.commit(w,S0,INITIAL,'ab38cf9abb1a3e6c1d74e2e2e4dbcfcffcc5e29eaa2c1201e8ed518c42b69881')
        anchor=d.make_anchor(c['input'],c['state'])
        s50=d.load(S50,expected_sha256=d.digest(S50))['mapping_session']
        b=d.build(s50,anchor)
        c2=self.commit(w,b,T50,'59e6619ed4bdba6ad04c6841f3bf44594d8334db50f2fd87d606fb79ef9efb65')
        self.assertEqual(c2['parent_commit_id'],c['commit_id'])
        with self.assertRaises(l.Conflict):stage(w,S0)
        self.assertEqual(w.current(),c2)
        s0=d.load(S0,expected_sha256=d.digest(S0))['mapping_session']
        rewind=d.build(s0,d.make_anchor(c2['input'],c2['state']))
        c3=self.commit(w,rewind)
        self.assertEqual(d.canonical(c3['input']),d.canonical(c['input']))
        self.assertEqual(c3['state'],c2['state'])
        self.assertNotEqual(c3['svg'],c['svg'])
        self.assertEqual(c3['revision'],3)
        self.assertEqual(c3['parent_commit_id'],c2['commit_id'])

    def test_two_independent_memories(self):
        a,b=l.LiveWork(),l.LiveWork()
        x=self.commit(a,S0,INITIAL,'ab38cf9abb1a3e6c1d74e2e2e4dbcfcffcc5e29eaa2c1201e8ed518c42b69881')
        y=self.commit(b,SR,RETAINED,'d2f6c1af6baa9cf0241d9365571304eaad6d701f474c66a5781487dd96460039')
        self.assertEqual(d.canonical(x['input']),d.canonical(y['input']))
        self.assertNotEqual(x['state'],y['state']);self.assertNotEqual(x['svg'],y['svg'])
        self.assertEqual(a.current(),x);self.assertEqual(b.current(),y)
