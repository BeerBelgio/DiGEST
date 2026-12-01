"""D4 integrated synthetic local lifecycle. No product implementation changes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_live as l
import digest_store as s
import digest_recovery as r
import digest_retention as q
from digest_durable import DurableWork, ReconciliationRequired
from test_digest_live import B0,B50,SVG0,SVG50,prepare,rev,review


def lifecycle(t, initial, advanced, *, stateful, expected_first, expected_second):
    with tempfile.TemporaryDirectory(prefix='D4-isolated-') as td:
        root=Path(td);src=root/'source';dest=root/'recovered';fork=root/'fork';folder=root/'backups'
        for p in (src,dest,fork,folder):p.mkdir()
        w=DurableWork.create_genesis(src);catalog=[]
        def next_data(c,data):
            if not stateful:return data
            m=d.load(data,expected_sha256=d.digest(data))['mapping_session']
            return d.build(m,d.make_anchor(c['input'],c['state']))
        def fingerprint(c):return (d.digest(c['svg']),None if c['state'] is None else d.digest(d.canonical(c['state'])))
        def approve(x,p,a):
            with patch.object(d,'preview',side_effect=AssertionError('unexpected render during confirmation')):
                c=x.confirm(**a);t.assertEqual(x.confirm(**a),c)
            t.assertEqual((c['svg'],c['state'],c['receipt']),(p['svg'],p['state'],p['receipt']))
            t.assertFalse(c['commit_receipt']['publication_authorized']);return c
        def export(x,path,name,pinned=False):
            h=x.status()['archive_sha256']
            with patch.object(d,'preview',side_effect=AssertionError('unexpected backup render')):
                cap=r.capture(path,expected_archive_sha256=h)
                r.export_file(cap['archive'],folder/name,expected_sha256=h)
                raw=r.read_backup(folder/name,expected_sha256=h)
            t.assertEqual(raw,(path/'live.json').read_bytes())
            catalog.append({'name':name,'sha256':h,'pinned':pinned});return raw,h
        p,a=prepare(w,initial);t.assertIsNone(w.current());t.assertIsNone(w.origin());t.assertFalse((src/'live.json').exists())
        c1=approve(w,p,a);t.assertEqual(fingerprint(c1),expected_first);o=w.origin();b1,h1=export(w,src,'01-root.json',True)
        # Two independently reopened handles prepare against the same archive.
        stale=DurableWork.open(src);p_stale,a_stale=prepare(stale,next_data(c1,advanced))
        p2,a2=prepare(w,next_data(c1,advanced));c2=approve(w,p2,a2);t.assertEqual(fingerprint(c2),expected_second)
        b2,h2=export(w,src,'02-root.json')
        with patch.object(d,'preview',side_effect=AssertionError('unexpected CAS render')):
            with t.assertRaises(s.Conflict):stale.confirm(**a_stale)
            t.assertTrue(stale.status()['reconciliation_required']);t.assertEqual(stale.current(),c1)
            with t.assertRaises(ReconciliationRequired):stale.reconcile()
        t.assertEqual((src/'live.json').read_bytes(),b2);del stale
        # A fresh interpreter, not merely a new object; verify exact latest retry.
        code="""import json,sys
from unittest.mock import patch
import digest_session as d
import digest_store as s
from digest_durable import DurableWork
with patch.object(d,'preview',side_effect=AssertionError('restart render')):
 w=DurableWork.open(sys.argv[1]); c=w.current(); assert w.confirm(**json.loads(sys.argv[2]))==c
 print(json.dumps({'sealed':s.seal(c)['sha256'],'origin':d.digest(d.canonical(w.origin())),'archive':w.status()['archive_sha256']}))
"""
        child=subprocess.run([sys.executable,'-B','-c',code,str(src),json.dumps(a2)],capture_output=True,text=True,timeout=30)
        t.assertEqual(child.returncode,0,child.stderr);t.assertEqual(json.loads(child.stdout),{'sealed':s.seal(c2)['sha256'],'origin':d.digest(d.canonical(o)),'archive':h2})
        del w;w=DurableWork.open(src);t.assertEqual(w.current(),c2);t.assertEqual(w.origin(),o)
        p3,a3=prepare(w,next_data(c2,initial));c3=approve(w,p3,a3);b3,h3=export(w,src,'03-root.json')
        if stateful:t.assertEqual(c3['state'],c2['state']);t.assertNotEqual(c3['svg'],c1['svg'])
        else:t.assertEqual(fingerprint(c3),expected_first)
        current,previous,origin=s.parse_envelope(b3);t.assertEqual((current,previous,origin),(c3,c2,o))
        t.assertEqual(c3['parent_commit_id'],c2['commit_id']);t.assertEqual(w.origin(),o)
        # Retirement is explicit and simulated only inside this test directory.
        wid=w.status()['work_id'];del w;(src/'live.json').unlink()
        with patch.object(d,'preview',side_effect=AssertionError('unexpected restore/fork-plan render')):
            raw=r.read_backup(folder/'03-root.json',expected_sha256=h3)
            kw=dict(expected_sha256=h3,expected_work_id=wid,expected_revision=3)
            with t.assertRaises(r.RecoveryConflict):r.restore_copy(raw,dest,source_retired=False,**kw)
            t.assertTrue(r.restore_copy(raw,dest,source_retired=True,**kw)['changed'])
            t.assertFalse(r.restore_copy(raw,dest,source_retired=True,**kw)['changed'])
            recovered=DurableWork.open(dest);t.assertEqual(recovered.current(),c3);t.assertEqual(recovered.origin(),o);t.assertEqual(recovered.confirm(**a3),c3)
            b=DurableWork.create_fork(fork,raw,expected_sha256=h3,revision=2)
        t.assertNotEqual(b.status()['work_id'],wid);t.assertIsNone(b.current());t.assertIsNone(b.origin());t.assertFalse((fork/'live.json').exists())
        p=b.preview(**rev(b));x=approve(b,p,review(b,p));t.assertEqual(fingerprint(x),fingerprint(c2));t.assertIsNone(x['parent_commit_id'])
        fo=b.origin();source=fo['intent']['source'];t.assertEqual(source['source_work_id'],wid);t.assertEqual(source['source_revision'],2);t.assertEqual(source['source_commit_id'],c2['commit_id']);t.assertEqual(source['source_archive_sha256'],h3);t.assertEqual(source['source_origin_sha256'],d.digest(d.canonical(o)))
        export(b,fork,'04-fork.json');p,a=prepare(b,next_data(x,initial));y=approve(b,p,a);fb,fh=export(b,fork,'05-fork.json');t.assertEqual(b.origin(),fo)
        t.assertEqual(y['parent_commit_id'],x['commit_id']);t.assertEqual(DurableWork.open(fork).origin(),fo);t.assertEqual((dest/'live.json').read_bytes(),b3)
        with patch.object(d,'preview',side_effect=AssertionError('unexpected planner render')),patch.object(s.Store,'save',side_effect=AssertionError('unexpected planner save')):
            before={p.name:p.read_bytes() for p in folder.iterdir()};plan=q.plan(folder,catalog,soft_budget=1);t.assertEqual(plan,q.plan(folder,list(reversed(catalog)),soft_budget=1))
            body=plan['body'];t.assertEqual(body['status'],'REVIEW');t.assertTrue(body['over_soft_budget']);t.assertFalse(body['deletion_authorized']);t.assertFalse(body['publication_authorized']);t.assertEqual(plan['sha256'],d.digest(d.canonical(body)))
            t.assertEqual([e['decision'] for e in body['entries']],['KEEP_PINNED','KEEP_RECENT','KEEP_RECENT','KEEP_RECENT','KEEP_RECENT'])
            t.assertEqual([e['origin_sha256'] for e in body['entries']],[d.digest(d.canonical(o))]*3+[d.digest(d.canonical(fo))]*2)
            hold=q.plan(folder,catalog+[{'name':'absent.json','sha256':'0'*64,'pinned':False}])['body'];t.assertEqual(hold['status'],'HOLD');t.assertEqual({e['decision'] for e in hold['entries']},{'HOLD'});t.assertFalse(hold['deletion_authorized'])
            t.assertEqual(before,{p.name:p.read_bytes() for p in folder.iterdir()});t.assertEqual((dest/'live.json').read_bytes(),b3);t.assertEqual((fork/'live.json').read_bytes(),fb)


class StatelessLifecycle(unittest.TestCase):
    def test_stateless_full_lifecycle(self):
        lifecycle(self,B0,B50,stateful=False,expected_first=(SVG0,None),expected_second=(SVG50,None))
