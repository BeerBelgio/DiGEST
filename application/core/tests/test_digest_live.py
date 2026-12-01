"""D2 local transaction checks: real D1 Signal Bars; fault injection named separately."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from threading import Barrier
import unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l

EVIDENCE = Path(__file__).resolve().parents[1] / 'evidence'
B0 = (EVIDENCE / 'bars-t0.json').read_bytes()
B50 = (EVIDENCE / 'bars-t50.json').read_bytes()
S0 = (EVIDENCE / 'studio37-t0.json').read_bytes()
SR = (EVIDENCE / 'studio37-retained.json').read_bytes()
SVG0 = 'aa81ab1105ad8f483d3bad6375e938e7cbebbaf0f2ab1ae68ba28ecca93337fd'
SVG50 = '26923e2c185858a932142f5f67b8c84baa317d5cd974062d53f72b078488e174'


def rev(w):
    s = w.status()
    return {k:s[k] for k in ('live_revision','draft_revision')}


def stage(w, data=B0):
    return w.stage(data, expected_sha256=d.digest(data), **rev(w))


def review(w, p):
    return w.review(preview_id=p['preview_id'], receipt_sha256=p['receipt_sha256'], **rev(w))


def prepare(w, data=B0):
    stage(w,data)
    p = w.preview(**rev(w))
    return p,review(w,p)


class Transaction(unittest.TestCase):
    def setUp(self):
        self.w = l.LiveWork()

    def commit(self,data=B0):
        p,a = prepare(self.w,data)
        return self.w.confirm(**a)

    def test_01_empty(self):
        self.assertIsNone(self.w.current())
        self.assertEqual(rev(self.w),{'live_revision':0,'draft_revision':0})
        with self.assertRaises(l.Conflict):self.w.preview(**rev(self.w))

    def test_02_draft_preview_review_no_live(self):
        stage(self.w)
        self.assertIsNone(self.w.current())
        p=self.w.preview(**rev(self.w))
        self.assertIsNone(self.w.current())
        review(self.w,p)
        self.assertIsNone(self.w.current())
        self.assertTrue(self.w.status()['reviewed'])

    def test_03_exact_preview_commit_no_render(self):
        p,a=prepare(self.w)
        with patch.object(d,'preview',side_effect=AssertionError('must not render')) as render:
            c=self.w.confirm(**a)
            render.assert_not_called()
        self.assertEqual(c['svg'],p['svg'])
        self.assertEqual(d.digest(c['svg']),SVG0)
        self.assertEqual(c['session'],B0)
        self.assertEqual(c['receipt'],p['receipt'])
        self.assertEqual(c['revision'],1)
        self.assertIsNone(c['parent_commit_id'])
        self.assertIsNone(c['state'])
        self.assertIs(c['commit_receipt']['publication_authorized'],False)
        self.assertEqual(c,self.w.current())

    def test_04_confirm_without_review(self):
        stage(self.w);p=self.w.preview(**rev(self.w))
        with self.assertRaises(l.Conflict):
            self.w.confirm(preview_id=p['preview_id'],receipt_sha256=p['receipt_sha256'],approval_id='not-approved',**rev(self.w))
        self.assertIsNone(self.w.current())

    def test_05_wrong_receipt_review(self):
        stage(self.w);p=self.w.preview(**rev(self.w))
        with self.assertRaises(l.Conflict):self.w.review(preview_id=p['preview_id'],receipt_sha256='0'*64,**rev(self.w))
        self.assertFalse(self.w.status()['reviewed'])

    def test_06_wrong_receipt_confirm(self):
        p,a=prepare(self.w);bad={**a,'receipt_sha256':'0'*64}
        with self.assertRaises(l.Conflict):self.w.confirm(**bad)
        self.assertIsNone(self.w.current())
        self.assertEqual(self.w.confirm(**a)['revision'],1)

    def test_07_wrong_approval(self):
        p,a=prepare(self.w)
        with self.assertRaises(l.Conflict):self.w.confirm(**{**a,'approval_id':'wrong'})
        self.assertIsNone(self.w.current())

    def test_08_review_retry(self):
        p,a=prepare(self.w)
        self.assertEqual(review(self.w,p),a)

    def test_09_confirm_retry_even_after_new_draft(self):
        p,a=prepare(self.w);c=self.w.confirm(**a)
        stage(self.w,B50);before=self.w.status()
        self.assertEqual(self.w.confirm(**a),c)
        self.assertEqual(self.w.status(),before)
        self.assertEqual(self.w.current(),c)

    def test_10_new_draft_invalidates_even_same_bytes(self):
        p,a=prepare(self.w);stage(self.w,B0)
        with self.assertRaises(l.Conflict):self.w.confirm(**a)
        self.assertIsNone(self.w.current())
        self.assertEqual(self.w.status()['draft_revision'],2)

    def test_11_repreview_invalidates_old_approval(self):
        p,a=prepare(self.w);p2=self.w.preview(**rev(self.w))
        self.assertEqual(p['svg'],p2['svg']);self.assertNotEqual(p['preview_id'],p2['preview_id'])
        with self.assertRaises(l.Conflict):self.w.confirm(**a)
        self.assertEqual(self.w.confirm(**review(self.w,p2))['revision'],1)

    def test_12_advance_parent_and_old_retry(self):
        p,a=prepare(self.w);c=self.w.confirm(**a);c2=self.commit(B50)
        self.assertEqual(c2['revision'],2);self.assertEqual(c2['parent_commit_id'],c['commit_id'])
        self.assertEqual(d.digest(c2['svg']),SVG50)
        with self.assertRaises(l.Conflict):self.w.confirm(**a)
        self.assertEqual(self.w.current(),c2)

    def test_13_stale_stage_and_preview(self):
        c=self.commit();before=self.w.status()
        with self.assertRaises(l.Conflict):self.w.stage(B50,expected_sha256=d.digest(B50),live_revision=0,draft_revision=1)
        with self.assertRaises(l.Conflict):self.w.preview(live_revision=0,draft_revision=1)
        self.assertEqual(self.w.status(),before);self.assertEqual(self.w.current(),c)

    def test_14_invalid_import_preserves_last_good_and_pending(self):
        c=self.commit();p,a=prepare(self.w,B50);before=self.w.status()
        with self.assertRaises(ValueError):self.w.stage(B0,expected_sha256='0'*64,**rev(self.w))
        self.assertEqual(self.w.status(),before);self.assertEqual(self.w.current(),c)
        self.assertEqual(self.w.confirm(**a)['revision'],2)

    def test_15_render_exception_revokes_approval(self):
        c=self.commit();p,a=prepare(self.w,B50)
        with patch.object(d,'preview',side_effect=RuntimeError('injected failure')):
            with self.assertRaisesRegex(RuntimeError,'injected failure'):self.w.preview(**rev(self.w))
        self.assertEqual(self.w.current(),c);self.assertIsNone(self.w.status()['pending_preview_id'])
        with self.assertRaises(l.Conflict):self.w.confirm(**a)

    def test_16_corrupt_renderer_receipt_rejected(self):
        c=self.commit();stage(self.w,B50)
        real=d.preview(B50,expected_sha256=d.digest(B50));real['receipt']['svg_sha256']='0'*64
        with patch.object(d,'preview',return_value=real):
            with self.assertRaisesRegex(ValueError,'receipt mismatch'):self.w.preview(**rev(self.w))
        self.assertEqual(self.w.current(),c);self.assertIsNone(self.w.status()['pending_preview_id'])

    def test_17_output_budget_and_unexpected_stateless_state(self):
        c=self.commit();stage(self.w,B50)
        real=d.preview(B50,expected_sha256=d.digest(B50))
        for changed in [{**real,'svg':b'x'*(l.MAX_SVG+1)},{**real,'state':{'bad':1}}]:
            with patch.object(d,'preview',return_value=changed):
                with self.assertRaises(ValueError):self.w.preview(**rev(self.w))
        self.assertEqual(self.w.current(),c)

    def test_18_returned_objects_do_not_alias(self):
        p,a=prepare(self.w);p['receipt']['d1_receipt']['svg_sha256']='changed';a2=dict(a)
        c=self.w.confirm(**a2);c['commit_receipt']['revision']=99;c['receipt']['d1_receipt'].clear()
        self.assertEqual(self.w.current()['commit_receipt']['revision'],1)
        self.assertEqual(self.w.current()['receipt']['d1_receipt']['svg_sha256'],SVG0)

    def test_19_cross_work_rejected(self):
        p,a=prepare(self.w);other=l.LiveWork();q,b=prepare(other)
        self.assertEqual(p['svg'],q['svg'])
        with self.assertRaises(l.Conflict):other.confirm(**a)
        self.assertIsNone(other.current());self.assertIsNone(self.w.current())
        self.assertEqual(other.confirm(**b)['revision'],1)

    def test_20_renderer_change_rejected(self):
        c=self.commit()
        with self.assertRaisesRegex(l.Conflict,'Renderer change'):stage(self.w,S0)
        self.assertEqual(self.w.current(),c)

    def test_21_studio37_missing_runtime_fail_closed(self):
        stage(self.w,S0)
        # Explicit missing-runtime fault, independent of workstation resources.
        with patch.object(d,'verify_runtime',side_effect=ValueError('runtime unavailable')):
            with self.assertRaisesRegex(ValueError,'runtime unavailable'):self.w.preview(**rev(self.w))
        self.assertIsNone(self.w.current());self.assertIsNone(self.w.status()['pending_preview_id'])

    def test_22_precommit_exception_preserves_last_good_and_retry(self):
        c=self.commit();p,a=prepare(self.w,B50);before=self.w.status()
        with patch.object(l,'_snapshot',side_effect=RuntimeError('injected before swap')):
            with self.assertRaisesRegex(RuntimeError,'injected before swap'):self.w.confirm(**a)
        self.assertEqual(self.w.current(),c);self.assertEqual(self.w.status(),before)
        self.assertEqual(self.w.confirm(**a)['revision'],2)

    def test_23_concurrent_duplicate_confirm(self):
        p,a=prepare(self.w);barrier=Barrier(2)
        def attempt():barrier.wait(timeout=5);return self.w.confirm(**a)
        with ThreadPoolExecutor(max_workers=2) as pool:
            f,g=pool.submit(attempt),pool.submit(attempt)
            self.assertEqual(f.result(timeout=5),g.result(timeout=5))
        self.assertEqual(self.w.current()['revision'],1)

    def test_24_concurrent_edit_vs_confirm(self):
        p,a=prepare(self.w);r=rev(self.w);barrier=Barrier(2)
        def attempt(fn):
            barrier.wait(timeout=5)
            try:return ('ok',fn())
            except l.Conflict:return ('conflict',None)
        with ThreadPoolExecutor(max_workers=2) as pool:
            f=pool.submit(attempt,lambda:self.w.confirm(**a))
            g=pool.submit(attempt,lambda:self.w.stage(B50,expected_sha256=d.digest(B50),**r))
            x,y=f.result(timeout=5),g.result(timeout=5)
        self.assertEqual(sorted([x[0],y[0]]),['conflict','ok'])
        if x[0]=='ok':self.assertEqual(self.w.current()['revision'],1)
        else:self.assertIsNone(self.w.current());self.assertEqual(self.w.status()['draft_revision'],2)

    def test_25_revision_type_validation(self):
        for bad in (False,0.0,-1,'0'):
            with self.assertRaises(ValueError):self.w.stage(B0,expected_sha256=d.digest(B0),live_revision=bad,draft_revision=0)
        self.assertIsNone(self.w.current())

    def test_26_no_shared_memory_between_instances(self):
        c=self.commit();other=l.LiveWork();self.assertIsNone(other.current());self.assertNotEqual(self.w.status()['work_id'],other.status()['work_id'])
        c2=other.confirm(**prepare(other,B50)[1]);self.assertEqual(c2['revision'],1)
        self.assertEqual(self.w.current(),c)

    def test_27_identical_confirmed_bytes_new_explicit_revision(self):
        c=self.commit();c2=self.commit()
        self.assertEqual(c['svg'],c2['svg']);self.assertEqual(c2['revision'],2)
        self.assertNotEqual(c2['commit_id'],c['commit_id'])
        self.assertEqual(c2['parent_commit_id'],c['commit_id'])

    def test_28_stateful_anchor_guard_with_historical_state_only(self):
        # Guard test using D1's sealed synthetic states, NOT a renderer execution.
        doc=d.load(S0,expected_sha256=d.digest(S0));a=doc['anchor']
        p=l._Preview('guard-only',l._Draft(1,0,S0,d.digest(S0),'studio37'),b'not rendered',d.canonical(a['state']),d.canonical(a['input']),b'', '')
        live=l._Live(1,'guard-only',None,p,(),b'')
        l._continuity(doc,live)
        retained=d.load(SR,expected_sha256=d.digest(SR))
        with self.assertRaisesRegex(l.Conflict,'Anchor must match'):l._continuity(retained,live)

if __name__=='__main__':unittest.main(verbosity=2)
