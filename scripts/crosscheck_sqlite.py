"""Independent cross-check of Task 1 in SQLite.

Loads orders.csv verbatim into an in-memory table and re-derives the summary with
SQL -- different parser, different engine, no shared code with task1_rules.py.
If the two agree, the numbers are not an artefact of one implementation.

Usage: python3 scripts/crosscheck_sqlite.py [orders.csv] [out/summary.json]
Prints the independent result and exits 1 on any disagreement.
"""

import csv
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RATE = 24200

CLASSIFY_SQL = """
CREATE TEMP TABLE classified AS
SELECT o.row AS row_number, o.order_id, o.customer_id, o.status, o.amount, o.currency,
  CASE
    WHEN o.row <> (SELECT MIN(r.row) FROM orders r WHERE r.order_id = o.order_id) THEN 'DUPLICATE'
    WHEN UPPER(TRIM(o.status)) <> 'COMPLETED' THEN 'STATUS'
    WHEN TRIM(COALESCE(o.amount, '')) = '' THEN 'MISSING_AMOUNT'
    WHEN TRIM(o.amount) NOT GLOB '*[0-9]*' THEN 'MISSING_AMOUNT'
    WHEN TRIM(o.amount) GLOB '-[0-9]*' THEN 'NEGATIVE_AMOUNT'
    WHEN UPPER(TRIM(o.currency)) NOT IN ('VND', 'USD') THEN 'CURRENCY'
    ELSE NULL
  END AS reason,
  CASE WHEN UPPER(TRIM(o.currency)) = 'USD'
       THEN CAST(TRIM(o.amount) AS INTEGER) * {rate}
       ELSE CAST(TRIM(o.amount) AS INTEGER) END AS revenue_vnd
FROM orders o;
"""


def load(connection, path):
    connection.execute(
        "CREATE TABLE orders (row INTEGER PRIMARY KEY, order_id TEXT, customer_id TEXT,"
        " status TEXT, amount TEXT, currency TEXT)"
    )
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    connection.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                index,
                (row.get("order_id") or "").strip(),
                (row.get("customer_id") or "").strip(),
                row.get("status"),
                row.get("amount"),
                row.get("currency"),
            )
            for index, row in enumerate(rows, start=2)  # header is row 1
        ],
    )
    return len(rows)


def derive(connection):
    connection.executescript(CLASSIFY_SQL.format(rate=RATE))
    reasons = dict(
        connection.execute(
            "SELECT reason, COUNT(*) FROM classified GROUP BY reason HAVING reason IS NOT NULL"
        ).fetchall()
    )
    valid_orders, revenue = connection.execute(
        "SELECT COUNT(*), COALESCE(SUM(revenue_vnd), 0) FROM classified WHERE reason IS NULL"
    ).fetchone()
    by_customer = dict(
        connection.execute(
            "SELECT customer_id, SUM(revenue_vnd) FROM classified"
            " WHERE reason IS NULL GROUP BY customer_id ORDER BY customer_id"
        ).fetchall()
    )
    duplicate_rows = [
        row for (row,) in connection.execute(
            "SELECT row_number FROM classified WHERE reason = 'DUPLICATE' ORDER BY row_number"
        ).fetchall()
    ]
    # Identity: every parsable, FX-converted amount in the file, before any filtering.
    total_parsable = connection.execute(
        "SELECT COALESCE(SUM(revenue_vnd), 0) FROM classified"
        " WHERE TRIM(amount) GLOB '[0-9]*' AND UPPER(TRIM(currency)) IN ('VND', 'USD')"
    ).fetchone()[0]
    unique_ids = connection.execute("SELECT COUNT(DISTINCT order_id) FROM classified").fetchone()[0]
    return {
        "valid_orders": valid_orders,
        "revenue_vnd": revenue,
        "revenue_by_customer": by_customer,
        "reasons": reasons,
        "duplicate_rows": duplicate_rows,
        "total_parsable_vnd": total_parsable,
        "unique_ids": unique_ids,
        "kept_by_status": sorted(
            sql for (sql,) in connection.execute(
                "SELECT status FROM classified WHERE reason IS NULL"
            ).fetchall()
        ),
    }


def main(argv):
    source = argv[1] if len(argv) > 1 else os.path.join(ROOT, "orders.csv")
    summary_path = argv[2] if len(argv) > 2 else os.path.join(ROOT, "out", "summary.json")

    connection = sqlite3.connect(":memory:")
    try:
        row_count = load(connection, source)
        derived = derive(connection)
    finally:
        connection.close()

    print(f"rows read: {row_count}, unique order_id: {derived['unique_ids']}")
    print(f"reasons: {derived['reasons']}")
    print(f"duplicate rows: {derived['duplicate_rows']}")
    print(f"valid orders: {derived['valid_orders']}, revenue_vnd: {derived['revenue_vnd']}")
    print(f"revenue by customer: {derived['revenue_by_customer']}")
    print(f"sum of parsable converted amounts (no filtering): {derived['total_parsable_vnd']}")
    print(
        f"identity: {derived['total_parsable_vnd']} - excluded amounts = "
        f"{derived['revenue_vnd']} (excluded = "
        f"{derived['total_parsable_vnd'] - derived['revenue_vnd']})"
    )

    if not os.path.exists(summary_path):
        print(f"no {summary_path} to compare against; independent result above only")
        return 0

    with open(summary_path, encoding="utf-8") as handle:
        pipeline = json.load(handle)

    expected = {
        "valid_orders": derived["valid_orders"],
        "revenue_vnd": derived["revenue_vnd"],
        "revenue_by_customer": derived["revenue_by_customer"],
    }
    if pipeline != expected:
        print(f"MISMATCH against {summary_path}")
        for key in ("valid_orders", "revenue_vnd", "revenue_by_customer"):
            if pipeline.get(key) != expected[key]:
                print(f"  {key}: pipeline={pipeline.get(key)} sqlite={expected[key]}")
        return 1

    print(f"MATCH: SQLite re-derivation equals {os.path.relpath(summary_path, ROOT)} exactly")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
