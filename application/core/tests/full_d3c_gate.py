"""Explicit stateful recovery/fork gate. Requires complete verified runtime/fonts."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
from digest_durable import DurableWork
from test_digest_live import S0,EVIDENCE,prepare

S50=(EVIDENCE/'studio37-t50.json').read_bytes()
INITIAL='3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666'
T50='debdc1ce3e43db6cb482e53d980750a8e756de8f341c6fe1180257c0efd6425f'
STATE0='ab38cf9abb1a3e6c1d74e2e2e4dbcfcffcc5e29eaa2c1201e8ed518c42b69881'
STATE50='59e6619ed4bdba6ad04c6841f3bf44594d8334db50f2fd87d606fb79ef9efb65'

class FullD3cGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):d.verify_runtime()
    def commit(self,w,data):
        p,a=prepare(w,data)
        with patch.object(d,'preview',side_effect=AssertionError('confirm must not render')):
            c=w.confirm(**a)
        self.assertEqual(c['svg'],p['svg']);self.assertEqual(c['state'],p['state'])
        return c,a
    def test_exact_restore_and_fork_plans(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';dest=root/'recovered';a=root/'early';b=root/'retained'
            for path in (src,dest,a,b):path.mkdir()
            w=DurableWork.create(src);c0,_=self.commit(w,S0)
            m50=d.load(S50,expected_sha256=d.digest(S50))['mapping_session'];c50,retry=self.commit(w,d.build(m50,d.make_anchor(c0['input'],c0['state'])))
            self.assertEqual((d.digest(c0['svg']),d.digest(d.canonical(c0['state']))),(INITIAL,STATE0))
            self.assertEqual((d.digest(c50['svg']),d.digest(d.canonical(c50['state']))),(T50,STATE50))
            h=w.status()['archive_sha256'];work=w.status()['work_id'];backup=root/'backup.json'
            with patch.object(d,'preview',side_effect=AssertionError('backup, restore or fork plan must not render')) as render:
                cap=r.capture(src,expected_archive_sha256=h);r.export_file(cap['archive'],backup,expected_sha256=h)
                raw=r.read_backup(backup,expected_sha256=h)
                # Simulated retirement/loss of the isolated source; never a real work.
                (src/'live.json').unlink();del w
                r.restore_copy(raw,dest,expected_sha256=h,expected_work_id=work,expected_revision=2,source_retired=True)
                recovered=DurableWork.open(dest);self.assertEqual(recovered.current(),c50);self.assertEqual(recovered.confirm(**retry),c50)
                self.assertEqual((dest/'live.json').read_bytes(),raw)
                early=r.fork_plan(raw,expected_sha256=h,revision=1);retained=r.fork_plan(raw,expected_sha256=h,revision=2)
                e=d.load(early['draft'],expected_sha256=early['receipt']['draft_sha256']);t=d.load(retained['draft'],expected_sha256=retained['receipt']['draft_sha256'])
                self.assertEqual(e['anchor'],d.make_anchor(c0['input'],c0['state']));self.assertEqual(t['anchor'],d.make_anchor(c50['input'],c50['state']))
                t['mapping_session']['timeline']['tick']=0
                b0=d.build(t['mapping_session'],t['anchor']);render.assert_not_called()
            x,_=self.commit(DurableWork.create(a),early['draft']);y,_=self.commit(DurableWork.create(b),b0)
            self.assertEqual(d.canonical(x['input']),d.canonical(y['input']));self.assertEqual(x['state'],c0['state']);self.assertEqual(y['state'],c50['state'])
            self.assertEqual(d.digest(x['svg']),INITIAL);self.assertNotEqual(x['svg'],y['svg'])
            self.assertEqual(len({x['receipt']['work_id'],y['receipt']['work_id'],work}),3)
            self.assertEqual((x['revision'],y['revision']),(1,1));self.assertEqual(recovered.current(),c50)
