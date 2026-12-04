"""Task 1 rule tests: the precedence table, one case per row of it."""

import unittest

from task1_rules import (
    CURRENCY,
    DUPLICATE,
    MISSING_AMOUNT,
    NEGATIVE_AMOUNT,
    STATUS,
    aggregate,
    classify_row,
)


def row(order_id="O1", customer_id="C1", status="COMPLETED", amount="100", currency="VND"):
    return {
        "row": 2,
        "order_id": order_id,
        "customer_id": customer_id,
        "status": status,
        "amount": amount,
        "currency": currency,
    }


class PrecedenceTests(unittest.TestCase):
    def test_duplicate_wins_over_everything(self):
        # Same id, and every other field wrong: still a duplicate.
        reason, revenue = classify_row(row(status="PENDING", amount="", currency="EUR"), {"O1"})
        self.assertEqual(reason, DUPLICATE)
        self.assertIsNone(revenue)

    def test_duplicate_of_an_excluded_row_is_duplicate(self):
        # The first occurrence was rejected for status; the repeat is still a duplicate.
        rows = [row(status="PENDING"), row(status="PENDING")]
        result = aggregate(rows)
        self.assertEqual([entry["reason"] for entry in result["excluded"]], [STATUS, DUPLICATE])

    def test_status_wins_over_missing_and_negative(self):
        for amount in ("", "-100", "abc"):
            with self.subTest(amount=amount):
                reason, _ = classify_row(row(status="REFUNDED", amount=amount), set())
                self.assertEqual(reason, STATUS)

    def test_missing_amount(self):
        reason, _ = classify_row(row(amount=""), set())
        self.assertEqual(reason, MISSING_AMOUNT)

    def test_whitespace_amount_is_missing(self):
        reason, _ = classify_row(row(amount="   "), set())
        self.assertEqual(reason, MISSING_AMOUNT)

    def test_non_integer_amount_is_missing(self):
        # No dedicated reason exists in the brief; no usable amount is the story.
        for amount in ("abc", "12.5", "1,000"):
            with self.subTest(amount=amount):
                reason, _ = classify_row(row(amount=amount), set())
                self.assertEqual(reason, MISSING_AMOUNT)

    def test_negative_wins_over_currency(self):
        reason, _ = classify_row(row(amount="-100", currency="EUR"), set())
        self.assertEqual(reason, NEGATIVE_AMOUNT)

    def test_negative_amount(self):
        reason, _ = classify_row(row(amount="-100"), set())
        self.assertEqual(reason, NEGATIVE_AMOUNT)

    def test_unsupported_currency(self):
        reason, _ = classify_row(row(amount="200", currency="EUR"), set())
        self.assertEqual(reason, CURRENCY)

    def test_currency_is_case_sensitive(self):
        reason, _ = classify_row(row(currency="vnd"), set())
        self.assertEqual(reason, CURRENCY)


class ValidRowTests(unittest.TestCase):
    def test_zero_amount_is_valid(self):
        reason, revenue = classify_row(row(amount="0"), set())
        self.assertIsNone(reason)
        self.assertEqual(revenue, 0)

    def test_vnd_passes_through(self):
        reason, revenue = classify_row(row(amount="300000"), set())
        self.assertIsNone(reason)
        self.assertEqual(revenue, 300000)

    def test_usd_converts_at_the_stated_rate(self):
        reason, revenue = classify_row(row(amount="22", currency="USD"), set())
        self.assertIsNone(reason)
        self.assertEqual(revenue, 22 * 24200)
        self.assertEqual(revenue, 532400)

    def test_surrounding_whitespace_is_tolerated(self):
        reason, revenue = classify_row(row(amount=" 490000 ", status=" COMPLETED "), set())
        self.assertIsNone(reason)
        self.assertEqual(revenue, 490000)


class AggregateTests(unittest.TestCase):
    def test_summary_sums_per_customer(self):
        rows = [
            row("O1", "C1", amount="100"),
            row("O2", "C1", amount="50"),
            row("O3", "C2", amount="7", currency="USD"),
        ]
        summary = aggregate(rows)["summary"]
        self.assertEqual(summary["valid_orders"], 3)
        self.assertEqual(summary["revenue_vnd"], 100 + 50 + 7 * 24200)
        self.assertEqual(summary["revenue_by_customer"], {"C1": 150, "C2": 169400})

    def test_excluded_rows_carry_their_csv_row_number(self):
        rows = [row("O1", amount=""), row("O1", amount="")]
        rows[0]["row"], rows[1]["row"] = 7, 9
        excluded = aggregate(rows)["excluded"]
        self.assertEqual(excluded[0], {"row": 7, "order_id": "O1", "reason": MISSING_AMOUNT})
        self.assertEqual(excluded[1], {"row": 9, "order_id": "O1", "reason": DUPLICATE})

    def test_customers_without_valid_orders_are_absent(self):
        rows = [row("O1", "C1"), row("O2", "C9", status="CANCELLED")]
        summary = aggregate(rows)["summary"]
        self.assertEqual(summary["revenue_by_customer"], {"C1": 100})


if __name__ == "__main__":
    unittest.main()
