"""Hosted qualification of the admission packaging only.

All information-profile bytes below originate in DataBrag's fictional mock
harness. No private input, actual owner decision, credential or artifact.
"""
import copy
import hashlib
import importlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_fc08_binding as PTEST
from fc08_admission import admission
from snapshot_provider import encode
from memory import Blocked
from . import snapshot_garden as G


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def offline(event, args):
    if event.startswith("socket.") or event in {
        "subprocess.Popen", "os.system", "os.posix_spawn", "os.exec",
        "os.fork", "os.forkpty"
    }:
        raise RuntimeError("Offline qualification: " + event)


class Admission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.addaudithook(offline)
        binding = Path(__file__).with_name("_fc08_local_binding.py")
        if binding.exists() or binding.is_symlink():
            raise AssertionError("Hosted test requires clean isolated workspace")
        # No default binding. Absence must fail closed.
        try:
            importlib.import_module(".real_admission", __package__)
        except ModuleNotFoundError as e:
            if e.name != __package__ + "._fc08_local_binding":
                raise
        else:
            raise AssertionError("Real admission unexpectedly enabled")
        b = PTEST.BindingTest()
        b.setUp()
        b.bind["projects"] = [
            {"id": "demo-alpha", "state": "ACTIVE", "collaboration": None},
            {"id": "demo-beta", "state": "HOLD", "collaboration": None}]
        b.bind["values"]["PROJECTS"] = 2
        data = encode(b.bind)
        cls.raw = admission(data, sha(data), b.f, b.c)
        cls.doc = json.loads(cls.raw)
        cls.decision = b"FC08-FICTIONAL-HOSTED-TEST-ONLY"
        source = ("SNAPSHOT_PIN = " + repr(sha(cls.raw)) + "\n"
                  + "DECISION_PIN = " + repr(sha(cls.decision)) + "\n"
                  + "SNAPSHOT_BYTES = " + repr(len(cls.raw)) + "\n"
                  + "SNAPSHOT_CUTOFF = " + repr(cls.doc["cutoff"]) + "\n")
        with binding.open("x", encoding="utf-8") as f:
            f.write(source)
        cls.addClassCleanup(binding.unlink)
        importlib.invalidate_caches()
        cls.R = importlib.import_module(".real_admission", __package__)
        cls.synthetic = (Path(cls.R.provider.__file__).parent /
                         "fixtures/fc08-snapshot.json").read_bytes()
        cls.candidate = cls.R.prepare_real(cls.raw, cls.decision)

    def test_exact_provider_and_receipt(self):
        R = self.R
        self.assertEqual(R.validate_exact(self.raw, self.decision), self.doc)
        v = R.validation_receipt(self.raw, self.decision)
        self.assertEqual(v["semantic_sha256"], R.operational._semantic(self.doc))
        self.assertEqual(v["snapshot_sha256"], sha(self.raw))
        self.assertEqual(v["provider_validator_commit"], R.DATABRAG_COMMIT)
        self.assertEqual(v["snapshot_output_commit"], None)
        self.assertFalse(v["publication_authorized"])
        self.assertEqual(v["credit_delta"], 0)

    def test_fictional_information_profile_render(self):
        R = self.R
        c = self.candidate
        r = json.loads(c.receipt)
        self.assertEqual(c.snapshot, self.raw)
        self.assertEqual(r["svg_sha256"], sha(c.svg))
        self.assertEqual(r["scope"], R.PROFILE)
        for k in ("metrics", "projects", "sources", "cutoff", "policy"):
            self.assertEqual(r[k], self.doc[k])
        self.assertEqual(len(r["mapping"]), 2)
        self.assertEqual(r["layout"]["scale"], 1)
        self.assertTrue(r["layout"]["geometry_translation_only"])
        self.assertEqual(r["layout"]["canopy_areas_before"], r["layout"]["occupancy"]["areas_px"])
        for row, m in zip(self.doc["projects"], r["mapping"]):
            self.assertEqual(m["id"], row["id"])
            self.assertEqual(m["project_state"], row["state"])
            self.assertIsNone(m["collaboration"])
            self.assertFalse(m["variegation"])
        self.assertEqual(r["display"], G.panel(self.doc))
        self.assertFalse(r["publication_authorized"])
        root = G.E._parse(c.svg)
        self.assertEqual(root.find(G.E.TAG("title")).text,
                         "Spatophillium Snapshot - real informational review - non-live")
        self.assertIn("real informational review; non-live",
                      root.find(G.E.TAG("desc")).text)
        self.assertFalse(root.xpath('.//*[local-name()="text" or local-name()="filter" or local-name()="script"]'))
        for p in self.doc["projects"]:
            self.assertNotIn(p["id"].encode(), c.svg)

    def test_determinism(self):
        self.assertEqual(self.R.prepare_real(self.raw, self.decision), self.candidate)

    def test_provider_rejects_semantic_or_canonical_fault(self):
        R = self.R
        for bad in (self.synthetic, self.raw+b"\n"):
            with self.assertRaises((ValueError, Blocked)):
                R.provider._informational(bad, sha(bad))
        doc = copy.deepcopy(self.doc)
        doc["sources"].pop()
        bad = encode(doc)
        with self.assertRaises((ValueError, Blocked)):
            R.provider._informational(bad, sha(bad))

    def test_exact_pin_and_last_good_separation(self):
        R = self.R
        c = self.candidate
        p = c.pin
        s = G.Candidate(self.synthetic, b"", b"{}")
        with patch.object(G, "_render_doc", side_effect=AssertionError("unexpected render")):
            for body, go in ((self.raw+b" ", self.decision),
                             (self.raw, self.decision+b" "), (self.synthetic, self.decision)):
                with self.assertRaises((ValueError, Blocked)):
                    R.prepare_real(body, go, last_good=c, previous_pin=p)
            with self.assertRaises(ValueError):
                R.prepare_real(self.raw, self.decision, last_good=s, previous_pin=s.pin)
            with self.assertRaises(ValueError):
                R.prepare_real(self.raw, self.decision, last_good=c, previous_pin="0"*64)
            bad = R.RealCandidate(c.snapshot, c.svg+b" ", c.receipt)
            with self.assertRaises(ValueError):
                R.prepare_real(self.raw, self.decision, last_good=bad, previous_pin=bad.pin)
            with self.assertRaises((ValueError, Blocked)):
                G.prepare(self.raw, expected=sha(self.raw), source_commit=R.DATABRAG_COMMIT)
            with self.assertRaises((ValueError, Blocked)):
                G.prepare(self.synthetic, expected=G.FIXTURE_PIN,
                          source_commit=G.PROVIDER_COMMIT, last_good=c, previous_pin=p)
            self.assertIs(R.prepare_real(self.raw, self.decision, last_good=c, previous_pin=p), c)
        self.assertEqual(c.pin, p)

    def test_render_fault_keeps_candidate(self):
        R = self.R
        c = self.candidate
        p = c.pin
        with patch.object(G, "_render_doc", side_effect=ValueError("injected")):
            with self.assertRaisesRegex(ValueError, "injected"):
                R.prepare_real(self.raw, self.decision)
        self.assertEqual(c.pin, p)

    def test_provider_binding_fails_closed(self):
        R = self.R
        with patch.dict(R.BLOBS, {"operational_snapshot.py": "0"*40}), \
             patch.object(G, "_render_doc", side_effect=AssertionError("unexpected render")):
            with self.assertRaisesRegex(ValueError, "Provider source binding"):
                R.prepare_real(self.raw, self.decision)
