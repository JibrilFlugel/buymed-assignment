"""v1 pricing tests: boundary table, input typing, and array-level behaviour."""

import json
import unittest

from pricing_rules import INVALID_INPUT, compute_v1, evaluate, evaluate_row

# (subtotal, shipping, automatic_discount, charged_shipping, total)
BOUNDARY_TABLE = (
    (0, 30000, 0, 30000, 30000),  # zero is a legal order
    (1, 30000, 0, 30000, 30001),
    (439999, 30000, 0, 30000, 469999),  # just below the discount
    (440000, 30000, 0, 30000, 470000),  # ">" is strict, so no discount at the threshold
    (440001, 30000, 44000, 30000, 426001),  # first discounted order
    (749999, 30000, 74999, 30000, 705000),  # cap not yet reached
    (750000, 30000, 75000, 30000, 705000),  # cap reached; same total as 749,999
    (959999, 30000, 75000, 30000, 914999),  # free shipping not yet
    (960000, 30000, 75000, 0, 885000),  # ">=" is inclusive
    (1000000, 30000, 75000, 0, 925000),
    (200000, 0, 0, 0, 200000),
    (1000000000, 30000, 75000, 0, 999925000),  # upper limit, cap absorbs it
    (1000000000, 1000000000, 75000, 0, 999925000),
)


class BoundaryTests(unittest.TestCase):
    def test_boundary_table(self):
        for subtotal, shipping, discount, charged, total in BOUNDARY_TABLE:
            with self.subTest(subtotal=subtotal, shipping=shipping):
                result = compute_v1(subtotal, shipping)
                self.assertEqual(result["automatic_discount"], discount)
                self.assertEqual(result["shipping"], charged)
                self.assertEqual(result["voucher_discount"], 0)
                self.assertEqual(result["total"], total)

    def test_total_matches_the_stated_formula(self):
        for subtotal in (0, 440000, 440001, 960000, 1000000000):
            result = compute_v1(subtotal, 30000)
            self.assertEqual(
                result["total"],
                subtotal - result["automatic_discount"] - result["voucher_discount"] + result["shipping"],
            )

    def test_discount_never_exceeds_cap_or_cut_of_the_subtotal(self):
        for subtotal in range(0, 1_000_001, 997):
            result = compute_v1(subtotal, 0)
            self.assertLessEqual(result["automatic_discount"], 75000)
            self.assertLessEqual(result["automatic_discount"], subtotal // 10)
            self.assertGreaterEqual(result["total"], 0)

    def test_discount_is_floored_not_rounded(self):
        # 440,003 -> 44,000.3 -> 44,000
        self.assertEqual(compute_v1(440003, 0)["automatic_discount"], 44000)
        # 449,999 -> 44,999.9 -> 44,999
        self.assertEqual(compute_v1(449999, 0)["automatic_discount"], 44999)

    def test_free_shipping_keyed_on_subtotal_before_discount(self):
        # 959,999 with a discount still pays shipping; 960,000 does not.
        self.assertEqual(compute_v1(959999, 30000)["shipping"], 30000)
        self.assertEqual(compute_v1(960000, 30000)["shipping"], 0)


class InvalidInputTests(unittest.TestCase):
    INVALID_SUBTOTALS = (True, False, "100", None, -1, 1000000001, [], {}, 1.5, 500000.5)
    INVALID_SHIPPINGS = (True, "30000", None, -1, 1000000001, 1.5, 30000.5)

    def test_bad_subtotal_and_shipping_are_invalid(self):
        for bad in self.INVALID_SUBTOTALS:
            with self.subTest(subtotal=bad):
                self.assertIsNone(compute_v1(bad, 30000))
        for bad in self.INVALID_SHIPPINGS:
            with self.subTest(shipping=bad):
                self.assertIsNone(compute_v1(100000, bad))

    def test_missing_fields_are_invalid(self):
        self.assertEqual(
            evaluate_row({"id": "X"}, 1), {"id": "X", "error": INVALID_INPUT}
        )

    def test_integral_float_is_accepted_as_that_integer(self):
        # JSON has one number type, so an integer may arrive written as 500000.0.
        element = json.loads('{"id": "F", "subtotal": 500000.0, "shipping": 30000.0}')
        self.assertEqual(
            evaluate_row(element, 1),
            evaluate_row({"id": "F", "subtotal": 500000, "shipping": 30000}, 1),
        )

    def test_fractional_float_is_invalid(self):
        element = json.loads('{"id": "F", "subtotal": 500000.5, "shipping": 0}')
        self.assertEqual(evaluate_row(element, 1), {"id": "F", "error": INVALID_INPUT})

    def test_integral_float_at_the_limit_is_accepted(self):
        self.assertEqual(compute_v1(1000000000.0, 0), compute_v1(1000000000, 0))

    def test_integral_float_outside_the_range_is_invalid(self):
        self.assertIsNone(compute_v1(1000000001.0, 0))

    def test_nan_and_infinity_are_invalid(self):
        for literal in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(literal=literal):
                element = json.loads('{"id": "N", "subtotal": %s, "shipping": 0}' % literal)
                self.assertEqual(evaluate_row(element, 1), {"id": "N", "error": INVALID_INPUT})

    def test_boolean_is_not_an_integer(self):
        element = json.loads('{"id": "B", "subtotal": true, "shipping": 1}')
        self.assertEqual(evaluate_row(element, 1), {"id": "B", "error": INVALID_INPUT})


class OutputShapeTests(unittest.TestCase):
    def test_valid_element_has_exactly_the_five_keys(self):
        result = evaluate_row({"id": "A", "subtotal": 500000, "shipping": 30000}, 1)
        self.assertEqual(
            list(result.keys()),
            ["id", "automatic_discount", "voucher_discount", "shipping", "total"],
        )

    def test_extra_fields_are_ignored(self):
        result = evaluate_row(
            {"id": "A", "subtotal": 500000, "shipping": 30000, "note": "x", "eligible": 1}, 1
        )
        self.assertNotIn("error", result)
        self.assertEqual(result["total"], 480000)

    def test_id_is_preserved_verbatim(self):
        result = evaluate_row({"id": "order-№7 ✓", "subtotal": 0, "shipping": 0}, 1)
        self.assertEqual(result["id"], "order-№7 ✓")

    def test_invalid_element_in_the_middle_does_not_stop_the_array(self):
        payload = [
            {"id": "A", "subtotal": 500000, "shipping": 30000},
            {"id": "B", "subtotal": "nope", "shipping": 30000},
            {"id": "C", "subtotal": 500000, "shipping": 30000},
        ]
        results = evaluate(payload, 1)
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]["total"], 480000)
        self.assertEqual(results[1], {"id": "B", "error": INVALID_INPUT})
        self.assertEqual(results[2]["total"], 480000)

    def test_empty_array(self):
        self.assertEqual(evaluate([], 1), [])

    def test_non_dict_element_reports_error(self):
        self.assertEqual(evaluate_row("not an object", 1), {"id": None, "error": INVALID_INPUT})
        self.assertEqual(evaluate_row(17, 1), {"id": None, "error": INVALID_INPUT})

    def test_non_string_id_reports_error_and_echoes_it(self):
        self.assertEqual(evaluate_row({"id": 5, "subtotal": 1, "shipping": 0}, 1),
                         {"id": 5, "error": INVALID_INPUT})


if __name__ == "__main__":
    unittest.main()
