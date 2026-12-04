"""v2 pricing tests: `eligible` drives the discount, `subtotal` drives the rest."""

import json
import unittest

from pricing_rules import INVALID_INPUT, VERSION_V2, compute_v2, evaluate, evaluate_row

# (subtotal, shipping, eligible, automatic_discount, charged_shipping, total)
TABLE = (
    (0, 30000, 0, 0, 30000, 30000),
    (500000, 30000, 440000, 0, 30000, 530000),  # eligible at the threshold: no discount
    (500000, 30000, 440001, 44000, 30000, 486000),  # one VND over: discount starts
    (500000, 30000, 500000, 50000, 30000, 480000),  # eligible = subtotal behaves like v1
    (960000, 30000, 300000, 0, 0, 960000),  # free shipping on subtotal, no discount
    (960000, 30000, 440000, 0, 0, 960000),
    (960000, 30000, 960000, 75000, 0, 885000),  # identical to v1 at eligible = subtotal
    (1200000, 30000, 750000, 75000, 0, 1125000),  # cap reached through eligible
    (1200000, 30000, 1200000, 75000, 0, 1125000),  # cap absorbs the larger base
    (900000, 50000, 449999, 44999, 50000, 905001),  # small discount, paid shipping
    (900000, 50000, 0, 0, 50000, 950000),  # eligible 0: nothing is discounted
)


class TableTests(unittest.TestCase):
    def test_table(self):
        for sub, ship, eligible, discount, charged, total in TABLE:
            with self.subTest(subtotal=sub, eligible=eligible):
                result = compute_v2(sub, ship, eligible)
                self.assertEqual(result["automatic_discount"], discount)
                self.assertEqual(result["voucher_discount"], 0)
                self.assertEqual(result["shipping"], charged)
                self.assertEqual(result["total"], total)

    def test_eligible_below_threshold_never_discounts(self):
        for eligible in range(0, 440_001, 4001):
            self.assertEqual(compute_v2(1_000_000, 0, eligible)["automatic_discount"], 0)

    def test_discount_follows_eligible_not_subtotal(self):
        # Same subtotal, wildly different eligible values.
        self.assertEqual(compute_v2(900000, 0, 100000)["automatic_discount"], 0)
        self.assertEqual(compute_v2(900000, 0, 800000)["automatic_discount"], 75000)

    def test_shipping_waived_on_full_subtotal_even_when_eligible_is_small(self):
        result = compute_v2(960000, 45000, 1)
        self.assertEqual(result["shipping"], 0)
        self.assertEqual(result["automatic_discount"], 0)
        self.assertEqual(result["total"], 960000)

    def test_eligible_equal_to_subtotal_minus_one(self):
        result = compute_v2(440001, 0, 440000)
        self.assertEqual(result["automatic_discount"], 0)
        self.assertEqual(result["total"], 440001)


class EligibleValidationTests(unittest.TestCase):
    def test_eligible_above_subtotal_is_invalid(self):
        self.assertIsNone(compute_v2(500000, 0, 500001))
        self.assertEqual(
            evaluate_row({"id": "X", "subtotal": 500000, "shipping": 0, "eligible": 500001}, VERSION_V2),
            {"id": "X", "error": INVALID_INPUT},
        )

    def test_eligible_is_required(self):
        self.assertEqual(
            evaluate_row({"id": "X", "subtotal": 500000, "shipping": 0}, VERSION_V2),
            {"id": "X", "error": INVALID_INPUT},
        )

    def test_invalid_eligible_types(self):
        for bad in (None, True, False, "100", -1, [], {}, 1.5, 100.5):
            with self.subTest(eligible=bad):
                self.assertIsNone(compute_v2(500000, 0, bad))

    def test_eligible_over_the_global_maximum(self):
        self.assertIsNone(compute_v2(1_000_000_001, 0, 1_000_000_000))

    def test_invalid_subtotal_still_invalid_with_good_eligible(self):
        self.assertEqual(
            evaluate_row({"id": "X", "subtotal": "5", "shipping": 0, "eligible": 5}, VERSION_V2),
            {"id": "X", "error": INVALID_INPUT},
        )

    def test_integral_float_eligible_is_accepted(self):
        self.assertEqual(compute_v2(500000, 0, 440001.0), compute_v2(500000, 0, 440001))
        self.assertIsNone(compute_v2(500000, 0, 440001.5))

    def test_integral_float_eligible_from_json_matches_integer_form(self):
        element = json.loads('{"id": "F", "subtotal": 500000, "shipping": 0, "eligible": 500000.0}')
        self.assertEqual(
            evaluate_row(element, VERSION_V2),
            evaluate_row({"id": "F", "subtotal": 500000, "shipping": 0, "eligible": 500000}, VERSION_V2),
        )


class ArrayTests(unittest.TestCase):
    def test_output_keys_unchanged_without_eligible(self):
        result = evaluate_row({"id": "A", "subtotal": 500000, "shipping": 30000, "eligible": 500000}, 2)
        self.assertEqual(
            list(result.keys()),
            ["id", "automatic_discount", "voucher_discount", "shipping", "total"],
        )

    def test_bad_eligible_does_not_stop_the_array(self):
        payload = [
            {"id": "A", "subtotal": 500000, "shipping": 0, "eligible": 500000},
            {"id": "B", "subtotal": 500000, "shipping": 0, "eligible": 900000},
            {"id": "C", "subtotal": 500000, "shipping": 0, "eligible": 0},
        ]
        results = evaluate(payload, VERSION_V2)
        self.assertEqual(results[0]["total"], 450000)
        self.assertEqual(results[1], {"id": "B", "error": INVALID_INPUT})
        self.assertEqual(results[2]["total"], 500000)

    def test_empty_array(self):
        self.assertEqual(evaluate([], VERSION_V2), [])


if __name__ == "__main__":
    unittest.main()
