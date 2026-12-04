"""Only shared-provider integration delta; canonical fixture is never edited."""
import copy
from pathlib import Path
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import snapshot_provider as P
from operational_snapshot import decode
from . import shared_snapshot as S


class SharedSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path(".fc08-provider/fixtures/fc08-snapshot.json").read_bytes()
        cls.doc = decode(cls.raw, S.FIXTURE_PIN)

    def test_exact_provider_values_and_full_provenance(self):
        svg, receipt = S.prepare(self.raw, expected=S.FIXTURE_PIN)
        self.assertEqual(receipt["snapshot_sha256"], S.FIXTURE_PIN)
        self.assertEqual(receipt["svg_sha256"], S.sha(svg))
        for key in ("metrics", "projects", "sources", "cutoff", "policy"):
            self.assertEqual(receipt[key], self.doc[key])
        self.assertEqual(receipt["provider_commit"], S.PROVIDER_COMMIT)
        self.assertFalse(receipt["publication_authorized"])
        self.assertFalse(receipt["artistic_acceptance"])
        self.assertEqual(receipt["credit_delta"], 0)
        self.assertEqual(receipt["metrics"]["PROJECTS"]["value"], 2)
        self.assertEqual([p["id"] for p in receipt["projects"]], ["demo-alpha", "demo-beta"])
        self.assertIsNone(receipt["projects"][0]["collaboration"])
        self.assertIs(receipt["projects"][1]["collaboration"], False)
        text = [n.text for n in ET.fromstring(svg).findall("s:text", S.NS)]
        self.assertEqual(dict(zip(text[::2], text[1::2])),
                         {S.metric_id(k): "N/A" if m["value"] is None else str(m["value"])
                          for k, m in self.doc["metrics"].items()})

    def test_missing_and_zero_are_visually_distinct(self):
        # A separate in-memory fictional variant; never changes the pinned fixture.
        variant = copy.deepcopy(self.doc)
        m = variant["metrics"]["ACTIVITIES"]
        m["value"] = 0
        m["evidence_sha256"] = P.digest([])
        raw = P.encode(variant)
        svg, receipt = S.prepare(raw, expected=S.sha(raw))
        root = ET.fromstring(svg)
        text = [n.text for n in root.findall("s:text", S.NS)]
        values = dict(zip(text[::2], text[1::2]))
        self.assertEqual(values["activities"], "0")
        self.assertEqual(values["test-sessions"], "N/A")
        self.assertIsNone(receipt["metrics"]["TEST SESSIONS"]["value"])
        self.assertEqual(receipt["metrics"]["ACTIVITIES"]["value"], 0)

    def test_wrong_digest_and_noncanonical_refused_before_render(self):
        with patch.object(S, "render", side_effect=AssertionError("must not render")):
            with self.assertRaises(ValueError):
                S.prepare(self.raw, expected="0"*64)
            raw = self.raw + b"\n"
            with self.assertRaises(ValueError):
                S.prepare(raw, expected=S.sha(raw))

    def test_resealed_invalid_or_real_input_refused_before_render(self):
        variants = []
        for field in ("unknown", "catalog", "real"):
            doc = copy.deepcopy(self.doc)
            if field == "unknown":
                doc["metrics"]["TEST SESSIONS"]["value"] = 0
            elif field == "catalog":
                doc["metrics"]["PROJECTS"]["value"] = 8
            else:
                doc["synthetic"] = False
            variants.append(P.encode(doc))
        with patch.object(S, "render", side_effect=AssertionError("must not render")):
            for raw in variants:
                with self.assertRaises(ValueError):
                    S.prepare(raw, expected=S.sha(raw))

    def test_determinism_no_acquisition_or_memory(self):
        with patch.object(P, "acquire", side_effect=AssertionError("consumer must not acquire")):
            first = S.prepare(self.raw, expected=S.FIXTURE_PIN)
            second = S.prepare(self.raw, expected=S.FIXTURE_PIN)
        self.assertEqual(first, second)
        self.assertEqual(first[1]["mode"], "A_STATELESS")


if __name__ == "__main__":
    unittest.main()
