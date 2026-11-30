"""Targeted native SVG gate; synthetic Studio37 export inventory, no cleanup."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import digest_session as d
import digest_store as s
import digest_recovery as r
import digest_retention as q
from digest_durable import DurableWork
from full_genesis_gate import S0,S50,INITIAL,T50,STATE0,STATE50
from test_digest_live import prepare

class NativeRetention(unittest.TestCase):
    @classmethod
    def setUpClass(cls): d.verify_runtime()
    def test_stateful_export_retention(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';src.mkdir();folder=root/'backups';folder.mkdir()
            w=DurableWork.create_genesis(src);catalog=[]
            def export(n,pinned=False):
                h=w.status()['archive_sha256'];raw=r.capture(src,expected_archive_sha256=h)['archive'];r.export_file(raw,folder/n,expected_sha256=h);catalog.append({'name':n,'sha256':h,'pinned':pinned});return raw
            def commit(data):
                p,a=prepare(w,data)
                with patch.object(d,'preview',side_effect=AssertionError('confirm render')):
                    c=w.confirm(**a)
                self.assertEqual((c['svg'],c['state']),(p['svg'],p['state']));return c
            def continued(c,data):
                return d.build(d.load(data,expected_sha256=d.digest(data))['mapping_session'],d.make_anchor(c['input'],c['state']))
            c1=commit(S0);self.assertEqual((d.digest(c1['svg']),d.digest(d.canonical(c1['state']))),(INITIAL,STATE0));o=w.origin();raw1=export('b1.json',True)
            c2=commit(continued(c1,S50));self.assertEqual((d.digest(c2['svg']),d.digest(d.canonical(c2['state']))),(T50,STATE50));export('b2.json')
            c3=commit(continued(c2,S0));self.assertEqual(c3['state'],c2['state']);raw3=export('b3.json');self.assertEqual(s.parse_envelope(raw3)[1]['revision'],2)
            h=d.digest(raw1);r.export_file(raw1,folder/'copy.json',expected_sha256=h);catalog.append({'name':'copy.json','sha256':h,'pinned':False})
            before={p.name:p.read_bytes() for p in folder.iterdir()};active=(src/'live.json').read_bytes()
            with patch.object(d,'preview',side_effect=AssertionError('planner render')),patch.object(s.Store,'save',side_effect=AssertionError('planner save')):
                plan=q.plan(folder,catalog,soft_budget=1);self.assertEqual(plan,q.plan(folder,list(reversed(catalog)),soft_budget=1))
            body=plan['body'];self.assertEqual(body['status'],'REVIEW');self.assertTrue(body['over_soft_budget']);self.assertFalse(body['deletion_authorized'])
            self.assertEqual([x['decision'] for x in body['entries']],['KEEP_PINNED','KEEP_RECENT','KEEP_RECENT','KEEP_PINNED']);self.assertEqual({x['origin_sha256'] for x in body['entries']},{d.digest(d.canonical(o))})
            self.assertEqual(before,{p.name:p.read_bytes() for p in folder.iterdir()});self.assertEqual(active,(src/'live.json').read_bytes());self.assertEqual(w.origin(),o)
