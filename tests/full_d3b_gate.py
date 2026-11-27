"""Prepared stateful D3b acceptance; explicitly separate from offline suite.
Requires exact complete D1 checkout and separately accepted D2 candidate.
"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l
import digest_store as s
from digest_durable import DurableWork
from test_digest_live import S0, EVIDENCE, prepare, stage

S50=(EVIDENCE/'studio37-t50.json').read_bytes()
INITIAL='3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666'
T50='debdc1ce3e43db6cb482e53d980750a8e756de8f341c6fe1180257c0efd6425f'
STATE0='ab38cf9abb1a3e6c1d74e2e2e4dbcfcffcc5e29eaa2c1201e8ed518c42b69881'
STATE50='59e6619ed4bdba6ad04c6841f3bf44594d8334db50f2fd87d606fb79ef9efb65'

class FullD3bGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d.verify_runtime()

    def commit_reopen(self,w,path,data):
        p,a=prepare(w,data)
        with patch.object(d,'preview',side_effect=AssertionError('no rerender on confirm/reopen/retry')) as render:
            c=w.confirm(**a)
            self.assertEqual(c['svg'],p['svg']);self.assertEqual(c['state'],p['state'])
            self.assertEqual(c['receipt'],p['receipt'])
            self.assertEqual(s.Store(path).read()['current'],c)
            w=DurableWork.open(path)
            self.assertEqual(w.current(),c);self.assertEqual(w.confirm(**a),c)
            render.assert_not_called()
        return w,c

    def test_persistent_stateful_lineage(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'work';path.mkdir();w=DurableWork.create(path)
            w,c=self.commit_reopen(w,path,S0)
            self.assertEqual(d.digest(c['svg']),INITIAL)
            self.assertEqual(d.digest(d.canonical(c['state'])),STATE0)
            m50=d.load(S50,expected_sha256=d.digest(S50))['mapping_session']
            b=d.build(m50,d.make_anchor(c['input'],c['state']))
            w,c2=self.commit_reopen(w,path,b)
            self.assertEqual(d.digest(c2['svg']),T50)
            self.assertEqual(d.digest(d.canonical(c2['state'])),STATE50)
            self.assertEqual(s.Store(path).read()['previous'],c)
            self.assertEqual(c2['parent_commit_id'],c['commit_id'])
            with self.assertRaises(l.Conflict):stage(w,S0)
            m0=d.load(S0,expected_sha256=d.digest(S0))['mapping_session']
            b=d.build(m0,d.make_anchor(c2['input'],c2['state']))
            w,c3=self.commit_reopen(w,path,b)
            self.assertEqual(d.canonical(c3['input']),d.canonical(c['input']))
            self.assertEqual(c3['state'],c2['state']);self.assertNotEqual(c3['svg'],c['svg'])
            self.assertEqual(c3['revision'],3);self.assertEqual(c3['parent_commit_id'],c2['commit_id'])
            self.assertEqual(s.Store(path).read()['previous'],c2)
