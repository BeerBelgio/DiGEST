"""Only the FC08 synthetic delta; no real consumer or historical work."""
import copy
import unittest
from unittest.mock import patch
from . import snapshot_render as S
from contract import canonical, digest, read_bundle, strict_load, validate
from integration.study37 import proposed_state
from lxml import etree as ET


class SnapshotRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.pin = S.fixture("initial")
        cls.next_raw, cls.next_pin = S.fixture("advance")
        cls.first = S.prepare(cls.raw, trusted_input_sha256=cls.pin, revision=1)
        cls.second = S.prepare(cls.next_raw, trusted_input_sha256=cls.next_pin,
                               revision=2, last_good=cls.first, expected=cls.first.pin)

    def test_artistic_mapping_and_actual_svg(self):
        svg, state, report = read_bundle(self.second.bundle)
        counts, origins, evidence, phases, mixed = validate(strict_load(self.next_raw))
        self.assertEqual(report["counts"], counts)
        self.assertEqual(state, proposed_state(origins, evidence, None, phases=phases))
        self.assertEqual(report["mixed_flower_projects"], 1)
        self.assertFalse(report["publication_authorized"])
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertTrue(root.xpath('.//*[local-name()="path"]'))
        self.assertFalse(root.xpath('.//*[local-name()="text" or local-name()="script"]'))
        self.assertNotEqual(read_bundle(self.first.bundle)[0], svg)

    def test_deterministic_without_previous(self):
        standalone = S.prepare(self.next_raw, trusted_input_sha256=self.next_pin, revision=2)
        self.assertEqual(standalone, self.second)

    def test_duplicate_and_unchanged_input_no_render(self):
        with patch.object(S, "generate", side_effect=AssertionError("unexpected render")):
            same = S.prepare(self.next_raw, trusted_input_sha256=self.next_pin, revision=2,
                             last_good=self.second, expected=self.second.pin)
            self.assertIs(same, self.second)
            new_ordinal = S.prepare(self.next_raw, trusted_input_sha256=self.next_pin, revision=3,
                                    last_good=self.second, expected=self.second.pin)
            self.assertEqual(new_ordinal.bundle, self.second.bundle)
            self.assertEqual(new_ordinal.revision, 3)

    def test_stale_conflicting_wrong_pin_keep_last_good(self):
        original = self.second.bundle
        cases = [(self.raw, self.pin, 1, self.second.pin),
                 (self.raw, self.pin, 2, self.second.pin),
                 (self.raw, "0"*64, 3, self.second.pin),
                 (self.raw, self.pin, 3, self.first.pin)]
        with patch.object(S, "generate", side_effect=AssertionError("unexpected render")):
            for raw, pin, revision, expected in cases:
                with self.subTest(revision=revision), self.assertRaises(ValueError):
                    S.prepare(raw, trusted_input_sha256=pin, revision=revision,
                              last_good=self.second, expected=expected)
        self.assertEqual(self.second.bundle, original)

    def test_invalid_input_or_render_failure_keep_last_good(self):
        doc = strict_load(self.next_raw)
        doc["fixture"] = "REAL"
        bad = canonical(doc)
        with self.assertRaises(ValueError):
            S.prepare(bad, trusted_input_sha256=digest(bad), revision=3,
                      last_good=self.second, expected=self.second.pin)
        original = self.first.bundle
        with patch.object(S, "generate", side_effect=ValueError("render failure")):
            with self.assertRaises(ValueError):
                S.prepare(self.next_raw, trusted_input_sha256=self.next_pin, revision=2,
                          last_good=self.first, expected=self.first.pin)
        self.assertEqual(self.first.bundle, original)

    def test_B_fixed_identity_seam_not_historical_migration(self):
        _, old, _ = read_bundle(self.first.bundle)
        counts, origins, evidence, phases, _ = validate(strict_load(self.next_raw))
        state = proposed_state(origins, evidence, old, phases=phases)
        self.assertEqual(set(state["projects"]), set(old["projects"]))
        for key, row in old["projects"].items():
            self.assertEqual(state["projects"][key]["pid"], row["pid"])
            self.assertGreaterEqual(state["projects"][key]["evidence_peak"], row["evidence_peak"])
        changed = copy.deepcopy(origins)
        key = next(iter(changed))
        del changed[key]
        with self.assertRaises(ValueError):
            proposed_state(changed, {k: evidence[k] for k in changed}, old,
                           phases={k: phases[k] for k in changed})


if __name__ == "__main__":
    unittest.main()
