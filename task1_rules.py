"""Task 1 domain rules: classify one order row and aggregate the cleaned set.

Pure functions only -- no file, CSV or JSON access lives here. Row numbers and
raw strings come from the caller (`task1_orders.py`), so the rules can be tested
without touching disk.

Precedence is fixed by the brief and is the whole point of this module: a row is
reported under the first reason that applies, in REASONS order.
"""

VND_PER_USD = 24_200
SUPPORTED_CURRENCIES = ("VND", "USD")
COMPLETED = "COMPLETED"

DUPLICATE = "DUPLICATE"
STATUS = "STATUS"
MISSING_AMOUNT = "MISSING_AMOUNT"
NEGATIVE_AMOUNT = "NEGATIVE_AMOUNT"
CURRENCY = "CURRENCY"

REASONS = (DUPLICATE, STATUS, MISSING_AMOUNT, NEGATIVE_AMOUNT, CURRENCY)


def _parse_amount(raw):
    """Return (amount, problem) for one raw amount cell.

    `problem` is a reason constant when the cell holds no usable amount. A value
    that is not an integer at all ("abc", "12.5") has no dedicated reason in the
    brief, so it is reported as MISSING_AMOUNT: no usable amount exists on the
    row. Empty and whitespace-only cells are the same case.
    """
    text = (raw or "").strip()
    if text == "":
        return None, MISSING_AMOUNT
    try:
        value = int(text)
    except ValueError:
        return None, MISSING_AMOUNT
    if value < 0:
        return None, NEGATIVE_AMOUNT
    return value, None


def classify_row(row, seen_ids):
    """Classify one row dict.

    `seen_ids` must hold the order_id of every earlier row, whether that row was
    accepted or excluded -- the brief dedupes on identity, not on validity, so a
    duplicate of an excluded order is still a DUPLICATE.

    Returns (reason, revenue_vnd); exactly one of the two is None.
    """
    order_id = (row.get("order_id") or "").strip()
    if order_id in seen_ids:
        return DUPLICATE, None
    if (row.get("status") or "").strip() != COMPLETED:
        return STATUS, None
    amount, problem = _parse_amount(row.get("amount"))
    if problem is not None:
        return problem, None
    currency = (row.get("currency") or "").strip()
    if currency not in SUPPORTED_CURRENCIES:
        return CURRENCY, None
    revenue = amount * VND_PER_USD if currency == "USD" else amount
    return None, revenue


def aggregate(rows):
    """Turn parsed rows into clean rows, excluded rows and the summary.

    `rows` is an iterable of dicts carrying "row" (1-based CSV line, header = 1),
    "order_id", "customer_id", "status", "amount" and "currency" as raw strings.
    """
    seen_ids = set()
    clean = []
    excluded = []
    for row in rows:
        order_id = (row.get("order_id") or "").strip()
        reason, revenue = classify_row(row, seen_ids)
        seen_ids.add(order_id)
        if reason is not None:
            excluded.append({"row": row["row"], "order_id": order_id, "reason": reason})
            continue
        clean.append(
            {
                "order_id": order_id,
                "customer_id": (row.get("customer_id") or "").strip(),
                "revenue_vnd": revenue,
            }
        )

    revenue_by_customer = {}
    for entry in clean:
        key = entry["customer_id"]
        revenue_by_customer[key] = revenue_by_customer.get(key, 0) + entry["revenue_vnd"]

    summary = {
        "valid_orders": len(clean),
        "revenue_vnd": sum(entry["revenue_vnd"] for entry in clean),
        "revenue_by_customer": dict(sorted(revenue_by_customer.items())),
    }
    return {"clean": clean, "excluded": excluded, "summary": summary}
