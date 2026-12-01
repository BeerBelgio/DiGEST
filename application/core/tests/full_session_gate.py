"""Explicit D1 integrated preview gate. Requires complete verified runtime and fonts.
Run from checkout root: python -B -m unittest discover -s tests -p full_session_gate.py -v
No installs, writes, server or oracle. Missing prerequisites are not a PASS.
"""
import unittest
import digest_session as d
from test_digest_session import HIST, fixture, retained_anchor

class FullSessionGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d.verify_runtime()

    def check(self, tick, anchor, svg, state):
        s=d.mapping.demo();s['timeline']['tick']=tick
        b=d.build(s,anchor);r=d.preview(b,expected_sha256=d.digest(b))
        self.assertEqual(d.digest(r['svg']),svg)
        self.assertEqual(d.digest(d.canonical(r['state'])),state)
        self.assertEqual(r['receipt']['svg_sha256'],svg)
        self.assertEqual(r['receipt']['state_sha256'],state)
        self.assertEqual(r['receipt']['session_sha256'],d.digest(b))
        self.assertIs(r['receipt']['publication_authorized'],False)
        return r

    def test_seek(self):
        a=d.make_anchor(fixture('initial'),HIST['initial']['state'])
        expected={0:('3d1336df0ba8cecbd3dfc72b79525bd30e8caaf521dffaa23abbb3d58912d666','ab38cf9abb1a3e6c1d74e2e2e4dbcfcffcc5e29eaa2c1201e8ed518c42b69881'),50:('debdc1ce3e43db6cb482e53d980750a8e756de8f341c6fe1180257c0efd6425f','59e6619ed4bdba6ad04c6841f3bf44594d8334db50f2fd87d606fb79ef9efb65')}
        outputs=[]
        for tick in (0,50,0,50):
            outputs.append(self.check(tick,a,*expected[tick]))
        self.assertEqual(outputs[0],outputs[2]);self.assertEqual(outputs[1],outputs[3])

    def test_same_input_retained_history(self):
        young=d.make_anchor(fixture('initial'),HIST['initial']['state']);retained=retained_anchor()
        s=d.mapping.demo();plans=[]
        for a in (young,retained):
            b=d.build(s,a);plans.append(d.plan(b,expected_sha256=d.digest(b)))
        self.assertEqual(d.canonical(plans[0]['input']),d.canonical(plans[1]['input']))
        self.assertNotEqual(plans[0]['previous'],plans[1]['previous'])
        self.check(0,retained,'c665e2a8da6b32a8ec7c48cf445e41048050c7215dd53416e65678f2ca4d9a9d','d2f6c1af6baa9cf0241d9365571304eaad6d701f474c66a5781487dd96460039')
