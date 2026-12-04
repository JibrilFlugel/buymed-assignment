"""Task 1 I/O: read orders.csv, write clean.csv / excluded.csv / summary.json.

All the judgement lives in `task1_rules`; this module only parses the CSV,
attaches 1-based line numbers (the brief counts the header as row 1) and writes
the three artefacts deterministically.
"""

import csv
import json
import os
import sys

from task1_rules import aggregate

REQUIRED_COLUMNS = ("order_id", "customer_id", "status", "amount", "currency")
CLEAN_COLUMNS = ("order_id", "customer_id", "revenue_vnd")
EXCLUDED_COLUMNS = ("row", "order_id", "reason")


def read_orders(path):
    """Read the order CSV into row dicts; the header is row 1."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = [name.strip() for name in (reader.fieldnames or [])]
        missing = [name for name in REQUIRED_COLUMNS if name not in fieldnames]
        if missing:
            raise ValueError(f"{path}: missing column(s) {', '.join(missing)}")
        rows = []
        for offset, raw in enumerate(reader, start=2):
            rows.append(
                {
                    "row": offset,
                    "order_id": raw.get("order_id") or "",
                    "customer_id": raw.get("customer_id") or "",
                    "status": raw.get("status") or "",
                    "amount": raw.get("amount") or "",
                    "currency": raw.get("currency") or "",
                }
            )
    return rows


def write_outputs(result, out_dir):
    """Write clean.csv, excluded.csv and summary.json under `out_dir`."""
    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(out_dir, "clean.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(CLEAN_COLUMNS)
        for entry in result["clean"]:
            writer.writerow([entry[column] for column in CLEAN_COLUMNS])

    with open(os.path.join(out_dir, "excluded.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(EXCLUDED_COLUMNS)
        for entry in sorted(result["excluded"], key=lambda item: item["row"]):
            writer.writerow([entry[column] for column in EXCLUDED_COLUMNS])

    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as handle:
        json.dump(result["summary"], handle, indent=2)
        handle.write("\n")


def main(argv):
    source = argv[1] if len(argv) > 1 else "orders.csv"
    out_dir = argv[2] if len(argv) > 2 else "out"

    result = aggregate(read_orders(source))
    write_outputs(result, out_dir)

    summary = result["summary"]
    print(
        f"{summary['valid_orders']} valid orders, "
        f"{summary['revenue_vnd']} VND, "
        f"{len(result['excluded'])} excluded rows -> {out_dir}/"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
