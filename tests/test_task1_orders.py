"""End-to-end Task 1 tests against the supplied orders.csv and the CLI."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

from task1_orders import read_orders, write_outputs
from task1_rules import aggregate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDERS = os.path.join(ROOT, "orders.csv")

# Verified by hand and independently by scripts/crosscheck_sqlite.py (README).
EXPECTED_VALID_ORDERS = 20
EXPECTED_REVENUE = 9_672_400
EXPECTED_BY_CUSTOMER = {
    "C01": 1_210_000,
    "C02": 1_860_000,
    "C03": 1_870_000,
    "C04": 1_130_000,
    "C05": 540_000,
    "C06": 1_060_000,
    "C07": 2_002_400,
}
EXPECTED_EXCLUDED = {
    "DUPLICATE": 5,
    "STATUS": 22,
    "MISSING_AMOUNT": 1,
    "NEGATIVE_AMOUNT": 1,
    "CURRENCY": 1,
}
EXPECTED_DUPLICATE_ROWS = [26, 38, 41, 45, 47]
EXPECTED_OUT_OF_PRECEDENCE_ROWS = {
    21: "MISSING_AMOUNT",  # O012 first copy, amount empty
    28: "NEGATIVE_AMOUNT",  # O018, -100
    48: "CURRENCY",  # O024, 200 EUR
}


class SuppliedFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_orders(ORDERS)
        cls.result = aggregate(cls.rows)

    def test_row_counting_starts_at_two(self):
        self.assertEqual(len(self.rows), 50)
        self.assertEqual(self.rows[0]["row"], 2)  # header is row 1
        self.assertEqual(self.rows[-1]["row"], 51)

    def test_valid_orders_and_revenue(self):
        summary = self.result["summary"]
        self.assertEqual(summary["valid_orders"], EXPECTED_VALID_ORDERS)
        self.assertEqual(summary["revenue_vnd"], EXPECTED_REVENUE)

    def test_revenue_by_customer(self):
        self.assertEqual(self.result["summary"]["revenue_by_customer"], EXPECTED_BY_CUSTOMER)

    def test_by_customer_sums_to_the_total(self):
        summary = self.result["summary"]
        self.assertEqual(sum(summary["revenue_by_customer"].values()), summary["revenue_vnd"])

    def test_exclusion_counts(self):
        counts = {}
        for entry in self.result["excluded"]:
            counts[entry["reason"]] = counts.get(entry["reason"], 0) + 1
        self.assertEqual(counts, EXPECTED_EXCLUDED)

    def test_count_identity(self):
        # 50 rows = 20 clean + 30 excluded, and 45 unique ids = 20 + 22 + 1 + 1 + 1.
        self.assertEqual(50, len(self.result["clean"]) + len(self.result["excluded"]))
        self.assertEqual(45, len({row["order_id"] for row in self.rows}))

    def test_duplicate_rows_are_the_later_copies(self):
        duplicate_rows = [e["row"] for e in self.result["excluded"] if e["reason"] == "DUPLICATE"]
        self.assertEqual(duplicate_rows, EXPECTED_DUPLICATE_ROWS)

    def test_zero_amount_row_survives(self):
        self.assertIn("O030", [entry["order_id"] for entry in self.result["clean"]])
        zero = [entry for entry in self.result["clean"] if entry["order_id"] == "O030"]
        self.assertEqual(zero[0]["revenue_vnd"], 0)

    def test_known_trap_rows(self):
        for row_number, reason in EXPECTED_OUT_OF_PRECEDENCE_ROWS.items():
            with self.subTest(row=row_number):
                found = [e for e in self.result["excluded"] if e["row"] == row_number]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["reason"], reason)

    def test_usd_row_is_converted(self):
        usd = [entry for entry in self.result["clean"] if entry["order_id"] == "O006"]
        self.assertEqual(usd[0]["revenue_vnd"], 532400)

    def test_no_unsupported_currency_or_negative_revenue_survives(self):
        for entry in self.result["clean"]:
            self.assertIsInstance(entry["revenue_vnd"], int)
            self.assertGreaterEqual(entry["revenue_vnd"], 0)


class CommandLineTests(unittest.TestCase):
    def test_cli_writes_three_artefacts(self):
        with tempfile.TemporaryDirectory() as out_dir:
            completed = subprocess.run(
                [sys.executable, "task1_orders.py", "orders.csv", out_dir],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn("20 valid orders", completed.stdout)

            with open(os.path.join(out_dir, "clean.csv"), encoding="utf-8") as handle:
                clean_lines = handle.read().strip().splitlines()
            with open(os.path.join(out_dir, "excluded.csv"), encoding="utf-8") as handle:
                excluded_lines = handle.read().strip().splitlines()
            with open(os.path.join(out_dir, "summary.json"), encoding="utf-8") as handle:
                summary = json.load(handle)

            self.assertEqual(clean_lines[0], "order_id,customer_id,revenue_vnd")
            self.assertEqual(len(clean_lines) - 1, 20)
            self.assertEqual(excluded_lines[0], "row,order_id,reason")
            self.assertEqual(len(excluded_lines) - 1, 30)
            self.assertEqual(summary["valid_orders"], 20)
            self.assertEqual(summary["revenue_vnd"], EXPECTED_REVENUE)

    def test_output_is_deterministic(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            write_outputs(aggregate(read_orders(ORDERS)), first)
            write_outputs(aggregate(read_orders(ORDERS)), second)
            for name in ("clean.csv", "excluded.csv", "summary.json"):
                with open(os.path.join(first, name), encoding="utf-8") as a:
                    with open(os.path.join(second, name), encoding="utf-8") as b:
                        self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
