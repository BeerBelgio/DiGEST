"""D2/D3 boundary regressions. Real stateless preview; no Studio37 claim."""
import unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l
import digest_store as s
from test_digest_live import B0,B50,prepare,stage,rev

class Boundary(unittest.TestCase):
    def setUp(self): self.w=l.LiveWork()
    def test_prepare_no_mutation(self):
        p,a=prepare(self.w);before=self.w.status()
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            token=self.w.prepare_confirmation(**a)
            self.assertEqual(self.w.status(),before);self.assertIsNone(self.w.current())
            c=self.w.adopt_confirmation(token)
        self.assertEqual(c['svg'],p['svg']);self.assertEqual(c,self.w.current())
    def test_stale_after_edit(self):
        _,a=prepare(self.w);t=self.w.prepare_confirmation(**a);stage(self.w,B50)
        with self.assertRaises(l.Conflict):self.w.adopt_confirmation(t)
        with self.assertRaises(l.Conflict):self.w.discard_confirmation(t)
        self.assertIsNone(self.w.current());self.assertTrue(self.w.status()['has_draft'])
    def test_foreign_token(self):
        _,a=prepare(self.w);t=self.w.prepare_confirmation(**a);other=l.LiveWork()
        with self.assertRaises(l.Conflict):other.adopt_confirmation(t)
        self.assertIsNone(other.current())
    def test_competing_tokens(self):
        _,a=prepare(self.w);t=self.w.prepare_confirmation(**a);u=self.w.prepare_confirmation(**a)
        c=self.w.adopt_confirmation(t)
        with self.assertRaises(l.Conflict):self.w.adopt_confirmation(u)
        self.assertEqual(self.w.current(),c)
    def test_detached_snapshot(self):
        _,a=prepare(self.w);t=self.w.prepare_confirmation(**a);c=t.snapshot();c['receipt']['work_id']='bad'
        self.assertNotEqual(c,t.snapshot());self.assertEqual(self.w.adopt_confirmation(t),t.snapshot())
    def test_discard_preserves_live(self):
        _,a=prepare(self.w);c=self.w.confirm(**a);_,a2=prepare(self.w,B50);t=self.w.prepare_confirmation(**a2)
        self.w.discard_confirmation(t);self.assertEqual(self.w.current(),c);self.assertFalse(self.w.status()['has_draft'])
        with self.assertRaises(l.Conflict):self.w.adopt_confirmation(t)
    def test_hydration_retry_no_render(self):
        _,a=prepare(self.w);c=self.w.confirm(**a)
        with patch.object(d,'preview',side_effect=AssertionError('unexpected render')):
            restored=l.LiveWork.from_validated_snapshot(s.unseal(s.seal(c)))
            self.assertEqual(restored.current(),c);t=restored.prepare_confirmation(**a);self.assertEqual(restored.adopt_confirmation(t),c)
    def test_retry_preserves_new_draft(self):
        _,a=prepare(self.w);c=self.w.confirm(**a);stage(self.w,B50);before=self.w.status()
        t=self.w.prepare_confirmation(**a);self.assertEqual(self.w.adopt_confirmation(t),c);self.assertEqual(self.w.status(),before)
    def test_failed_approval_no_mutation(self):
        _,a=prepare(self.w);before=self.w.status();a['approval_id']='bad'
        with self.assertRaises(l.Conflict):self.w.prepare_confirmation(**a)
        self.assertEqual(self.w.status(),before);self.assertIsNone(self.w.current())
    def test_validation_precedes_hydration(self):
        _,a=prepare(self.w);c=self.w.confirm(**a);c['svg']+=b'x'
        with self.assertRaises(ValueError):s.unseal(s.seal(c))
