"""Backward compatibility: v2 with `eligible = subtotal` must equal v1, everywhere.

The brief asks for this explicitly ("verify that the old behavior is not broken
when eligible = subtotal"), so the check is a property over a grid rather than a
handful of examples, plus the supplied sample arrays compared element by element.
"""

import json
import os
import unittest

from pricing_rules import VERSION_V1, VERSION_V2, compute_v1, compute_v2, evaluate, evaluate_row

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BOUNDARIES = (0, 1, 439_999, 440_000, 440_001, 449_999, 749_998, 749_999, 750_000,
              750_001, 959_999, 960_000, 960_001, 1_000_000_000)
SHIPPINGS = (0, 1, 30_000, 45_000, 1_000_000_000)


def subtotal_grid():
    return sorted(set(BOUNDARIES) | set(range(0, 1_200_001, 13)))


class RegressionPropertyTests(unittest.TestCase):
    def test_v2_matches_v1_when_eligible_equals_subtotal(self):
        compared = 0
        for subtotal in subtotal_grid():
            for shipping in SHIPPINGS:
                expected = compute_v1(subtotal, shipping)
                actual = compute_v2(subtotal, shipping, subtotal)
                if expected != actual:
                    self.fail(f"divergence at subtotal={subtotal}, shipping={shipping}: "
                              f"v1={expected} v2={actual}")
                compared += 1
        # Guard against a silently empty grid.
        self.assertGreater(compared, 300_000)

    def test_output_element_identical_at_element_level(self):
        for subtotal in BOUNDARIES:
            element = {"id": "X", "subtotal": subtotal, "shipping": 30_000}
            upgraded = {"id": "X", "subtotal": subtotal, "shipping": 30_000, "eligible": subtotal}
            self.assertEqual(evaluate_row(element, VERSION_V1), evaluate_row(upgraded, VERSION_V2))


class SuppliedSampleTests(unittest.TestCase):
    def _load(self, name):
        with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
            return json.load(handle)

    def test_sample_v1_upgraded_to_v2_gives_identical_output(self):
        sample = self._load("sample_v1.json")
        upgraded = [dict(element, eligible=element["subtotal"]) for element in sample]
        self.assertEqual(evaluate(sample, VERSION_V1), evaluate(upgraded, VERSION_V2))

    def test_sample_v1_matches_v1_golden_output(self):
        results = evaluate(self._load("sample_v1.json"), VERSION_V1)
        # sample_v1 tops out at 439,999, so nothing is discounted and shipping is paid.
        self.assertEqual(
            [(r["id"], r["automatic_discount"], r["shipping"], r["total"]) for r in results],
            [("S1", 0, 30000, 30000), ("S2", 0, 30000, 30001), ("S3", 0, 30000, 469999)],
        )

    def test_sample_v2_matches_v2_golden_output(self):
        results = evaluate(self._load("sample_v2.json"), VERSION_V2)
        self.assertEqual(
            [(r["id"], r["automatic_discount"], r["shipping"], r["total"]) for r in results],
            [("S1", 0, 30000, 30000), ("S2", 0, 30000, 30001), ("S3", 0, 30000, 469999)],
        )


if __name__ == "__main__":
    unittest.main()
