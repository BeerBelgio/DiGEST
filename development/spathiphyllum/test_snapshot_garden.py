"""Targeted FC08 garden delta only. Synthetic inputs from pinned provider."""
import json
import unittest
from unittest.mock import patch
from pathlib import Path
from lxml import etree as ET
from operational_snapshot import decode
from . import snapshot_garden as G
from .snapshot_fixtures import generate
from .shared_snapshot import FIXTURE_PIN, PROVIDER_COMMIT, sha


class Garden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path(".fc08-provider/fixtures/fc08-snapshot.json").read_bytes()
        cls.multi = generate()
        cls.nine = generate(9)
        cls.ten = generate(10)
        cls.first = G.prepare(cls.raw,expected=FIXTURE_PIN,source_commit=PROVIDER_COMMIT)
        cls.second = G.prepare(cls.multi,expected=sha(cls.multi),source_commit=PROVIDER_COMMIT)
        cls.ninth = G.prepare(cls.nine,expected=sha(cls.nine),source_commit=PROVIDER_COMMIT)
        cls.tenth = G.prepare(cls.ten,expected=sha(cls.ten),source_commit=PROVIDER_COMMIT)

    def verify(self,candidate,n):
        doc=decode(candidate.snapshot,sha(candidate.snapshot))
        r=json.loads(candidate.receipt)
        for k in ("metrics","sources","projects","cutoff","policy"):
            self.assertEqual(r[k],doc[k])
        self.assertEqual(r["svg_sha256"],sha(candidate.svg))
        self.assertEqual(r["snapshot_sha256"],sha(candidate.snapshot))
        self.assertEqual(len(r["mapping"]),n)
        self.assertEqual({m["id"] for m in r["mapping"]},{p["id"] for p in doc["projects"]})
        self.assertEqual(len({m["seed"] for m in r["mapping"]}),n)
        for m,p in zip(r["mapping"],doc["projects"]):
            self.assertEqual(m["id"],p["id"])
            self.assertIs(m["collaboration"],p["collaboration"])
            self.assertEqual(m["variegation"],p["collaboration"] is True)
            self.assertTrue(all(m[k] is None for k in ("observed","cycles","maturity")))
        root=ET.fromstring(candidate.svg)
        self.assertFalse(root.xpath('.//*[local-name()="text" or local-name()="script"]'))
        desc=root.xpath('.//*[local-name()="desc"]')[0].text
        self.assertIn("TEST SESSIONS: N/A",desc)
        self.assertIn("BUILDS: "+str(doc["metrics"]["BUILDS"]["value"])+" F",desc)
        self.assertEqual(len(root.xpath('.//*[local-name()="filter"]')),
                         sum(p["collaboration"] is True for p in doc["projects"]))
        self.assertEqual(root.find("{http://www.w3.org/2000/svg}title").text,"Spatophillium Snapshot - synthetic review")
        self.assertFalse(r["publication_authorized"])
        self.assertEqual(r["credit_delta"],0)
        return r

    def test_original_two_and_nullable(self):
        self.verify(self.first,2)

    def test_multi_source_and_ten(self):
        r=self.verify(self.second,2)
        self.assertEqual(len({s["source_id"] for s in r["sources"]}),2)
        self.assertEqual(len({s["cutoff"] for s in r["sources"]}),2)
        self.verify(self.tenth,10)

    def test_dynamic_three_and_identity_seed(self):
        raw=generate(3)
        candidate=G.prepare(raw,expected=sha(raw),source_commit=PROVIDER_COMMIT)
        r=self.verify(candidate,3)
        ten=json.loads(self.tenth.receipt)
        self.assertEqual({x["id"]:x["seed"] for x in r["mapping"]},
                         {x["id"]:x["seed"] for x in ten["mapping"][:3]})

    def test_determinism(self):
        self.assertEqual(self.first,G.prepare(self.raw,expected=FIXTURE_PIN,source_commit=PROVIDER_COMMIT))
        self.assertEqual(self.multi,generate())

    def test_zero_and_unknown(self):
        raw=generate(zero=True)
        c=G.prepare(raw,expected=sha(raw),source_commit=PROVIDER_COMMIT)
        r=self.verify(c,2)
        self.assertEqual(r["display"]["ACTIVITIES"],"0")
        self.assertEqual(r["display"]["TEST SESSIONS"],"N/A")

    def test_noop_invalid_stale_and_failure_keep_last_good(self):
        old=self.second
        pin=old.pin
        self.assertIs(G.prepare(self.multi,expected=sha(self.multi),source_commit=PROVIDER_COMMIT,
                                last_good=old,previous_pin=pin),old)
        newer=generate(3,cutoffs={"101":"2026-11-24T13:00:00Z","102":"2026-11-24T14:00:00Z"})
        stale=generate(3,cutoffs={"101":"2026-11-24T11:00:00Z","102":"2026-11-24T14:00:00Z"})
        with patch.object(G,"render_doc",side_effect=ValueError("injected render failure")) as f:
            for raw,expected,previous in [(self.multi,"0"*64,pin),(stale,sha(stale),pin),
                                          (self.ten,sha(self.ten),pin),(newer,sha(newer),"0"*64)]:
                with self.assertRaises(ValueError):
                    G.prepare(raw,expected=expected,source_commit=PROVIDER_COMMIT,last_good=old,previous_pin=previous)
            self.assertEqual(f.call_count,0)
            with self.assertRaisesRegex(ValueError,"injected"):
                G.prepare(newer,expected=sha(newer),source_commit=PROVIDER_COMMIT,last_good=old,previous_pin=pin)
            self.assertEqual(f.call_count,1)
        self.assertEqual(old.pin,pin)

    def test_centric_expansion_no_compression_and_peripheral(self):
        for c,n in ((self.first,2),(self.ninth,9),(self.tenth,10)):
            r=self.verify(c,n); l=r["layout"]
            self.assertEqual(l["scale"],1)
            self.assertTrue(l["geometry_translation_only"])
            self.assertEqual(l["canopy_areas_before"],l["occupancy"]["areas_px"])
            self.assertEqual(l["placement"][0]["side"],"core")
            previous=[l["placement"][0]["anchor"][0]]
            for row in l["placement"][1:]:
                x=row["anchor"][0]
                self.assertTrue(x<min(previous) if row["side"]=="left" else x>max(previous))
                previous.append(x)
            root=ET.fromstring(c.svg)
            G.E._r6_dimensions(root,l["world"])
            self.assertEqual(len(root.xpath('.//*[local-name()="clipPath"]')),len(set(root.xpath('.//*[local-name()="clipPath"]/@id'))))
            self.assertEqual(r["display"]["TEST SESSIONS"],"N/A")
        a=json.loads(self.ninth.receipt)["layout"]["world"]
        b=json.loads(self.tenth.receipt)["layout"]["world"]
        self.assertGreater(a[2]-a[0],1200)
        self.assertGreaterEqual(b[2]-b[0],a[2]-a[0])

    def test_fixed_comparison_and_legacy_snapshot_bytes(self):
        # Exact previous accepted fixed candidate output, same provider bytes.
        for c,pin in ((self.first,"9a6c8558afc5e39a3c7081733e3014d8be747ca2cb00cc4af7a61cc3f4d9a154"),
                      (self.tenth,"f138af7bd596294c7d7384c15ff8fe90dcf7b9fbc866983c90e82ba14af59368")):
            svg,_,_,_=G.render_doc(decode(c.snapshot,sha(c.snapshot)),centric=False)
            self.assertEqual(sha(svg),pin)
            self.assertNotEqual(svg,c.svg)
        with self.assertRaises(ValueError):
            G.E._r6_dimensions(ET.fromstring(self.first.svg),[0,0,1201,530])

    def test_review_outputs(self):
        # Output paths are fresh isolated CI directory, never historic work.
        out=Path("fc08-garden-review")
        out.mkdir(exist_ok=False)
        for name,c in (("canonical-n2",self.first),("multi-n2",self.second),("multi-n9",self.ninth),("multi-n10",self.tenth)):
            G.write_review(c,out/name)
            svg,_,_,_=G.render_doc(decode(c.snapshot,sha(c.snapshot)),centric=False)
            (out/name/"fixed-comparison.svg").write_bytes(svg)

if __name__=="__main__":
    unittest.main()
