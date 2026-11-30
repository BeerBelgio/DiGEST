"""Native stateful Genesis gate: requires exact runtime and qualified fonts."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_origin as g
import digest_store as s
import digest_recovery as r
from digest_durable import DurableWork
from test_digest_live import S0,EVIDENCE,rev,review,prepare

S50=(EVIDENCE/'studio37-t50.json').read_bytes()
INITIAL='3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666'
T50='debdc1ce3e43db6cb482e53d980750a8e756de8f341c6fe1180257c0efd6425f'
STATE0='ab38cf9abb1a3e6c1d74e2e2e4dbcfcffcc5e29eaa2c1201e8ed518c42b69881'
STATE50='59e6619ed4bdba6ad04c6841f3bf44594d8334db50f2fd87d606fb79ef9efb65'

class NativeGenesis(unittest.TestCase):
    @classmethod
    def setUpClass(cls): d.verify_runtime()
    def confirmed(self,w,p,a):
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render during confirm')):
            c=w.confirm(**a)
            self.assertEqual(w.confirm(**a),c)
        self.assertEqual((c['svg'],c['state']),(p['svg'],p['state']));return c
    def commit(self,w,data): return self.confirmed(w,*prepare(w,data))
    def continued(self,c,data):
        m=d.load(data,expected_sha256=d.digest(data))['mapping_session']
        return d.build(m,d.make_anchor(c['input'],c['state']))
    def test_stateful_fork_retention_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';branch=root/'branch';restored=root/'restored'
            for path in (src,branch,restored):path.mkdir()
            w=DurableWork.create_genesis(src);c1=self.commit(w,S0);c2=self.commit(w,self.continued(c1,S50))
            self.assertEqual((d.digest(c1['svg']),g.sha(c1['state'])),(INITIAL,STATE0))
            self.assertEqual((d.digest(c2['svg']),g.sha(c2['state'])),(T50,STATE50))
            h=w.status()['archive_sha256'];raw=r.capture(src,expected_archive_sha256=h)['archive']
            with patch.object(d,'preview',side_effect=AssertionError('fork planning must not render')):
                b=DurableWork.create_fork(branch,raw,expected_sha256=h,revision=1)
            p=b.preview(**rev(b));a=review(b,p);x=self.confirmed(b,p,a)
            self.assertEqual((x['svg'],x['state']),(c1['svg'],c1['state']));self.assertIsNone(x['parent_commit_id'])
            o=b.origin();self.assertEqual(o['intent']['source']['source_state_sha256'],STATE0)
            self.assertEqual(o['intent']['source']['source_origin_sha256'],g.sha(w.origin()))
            y=self.commit(b,self.continued(x,S50));z=self.commit(b,self.continued(y,S0))
            self.assertEqual((y['svg'],y['state']),(c2['svg'],c2['state']));self.assertEqual(z['state'],y['state']);self.assertNotEqual(z['svg'],x['svg'])
            bh=b.status()['archive_sha256'];cp=r.capture(branch,expected_archive_sha256=bh)['archive'];self.assertEqual(s.parse_envelope(cp)[1]['revision'],2)
            self.assertEqual((src/'live.json').read_bytes(),raw)
            (branch/'live.json').unlink()  # simulated retirement in isolated test only
            with patch.object(d,'preview',side_effect=AssertionError('restore must not render')):
                r.restore_copy(cp,restored,expected_sha256=bh,expected_work_id=b.status()['work_id'],expected_revision=3,source_retired=True)
                q=DurableWork.open(restored);self.assertEqual(q.origin(),o);self.assertEqual(q.current(),z)
            self.assertEqual((restored/'live.json').read_bytes(),cp)
