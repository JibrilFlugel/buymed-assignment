"""Pricing rules for Task 2 (v1) and Task 3 (v2). Pure functions, integer VND.

v2 is a strict superset of v1: it moves the discount condition and base onto
`eligible` and leaves everything else alone, so `v2(s, ship, eligible=s)` must
reproduce `v1(s, ship)` for every input. `tests/test_regression.py` pins that.

Nothing here reads files, stdin or argv -- `pricing_cli.py` does the I/O.
"""

MAX_VND = 1_000_000_000
DISCOUNT_THRESHOLD = 440_000
DISCOUNT_DIVISOR = 10  # 10%, applied with integer floor division
DISCOUNT_CAP = 75_000
FREE_SHIPPING_THRESHOLD = 960_000
VOUCHER_DISCOUNT = 0
INVALID_INPUT = "INVALID_INPUT"

VERSION_V1 = 1
VERSION_V2 = 2


def _as_amount(value):
    """Return `value` as a whole number inside [0, MAX_VND], else None.

    `bool` is a subclass of `int` in Python and is rejected first. JSON has one
    integer type, so a generator may emit an integral value as `500000.0`; a
    float is accepted only when it is exactly integral and is then treated as
    that integer. Fractional decimals (`500000.5`, `30000.5`) are not amounts.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        amount = value
    elif isinstance(value, float):
        if not value.is_integer():  # also False for nan and inf
            return None
        amount = int(value)
    else:
        return None
    if amount < 0 or amount > MAX_VND:
        return None
    return amount


def _automatic_discount(base):
    """10% of `base`, floored, capped at 75,000; nothing at or below 440,000."""
    if base <= DISCOUNT_THRESHOLD:
        return 0
    return min(base // DISCOUNT_DIVISOR, DISCOUNT_CAP)


def compute_v1(subtotal, shipping):
    """v1 payment breakdown, or None when either field is not a valid amount."""
    sub = _as_amount(subtotal)
    ship = _as_amount(shipping)
    if sub is None or ship is None:
        return None

    discount = _automatic_discount(sub)
    # Free shipping is keyed on the subtotal before any discount.
    charged_shipping = 0 if sub >= FREE_SHIPPING_THRESHOLD else ship
    return {
        "automatic_discount": discount,
        "voucher_discount": VOUCHER_DISCOUNT,
        "shipping": charged_shipping,
        "total": sub - discount - VOUCHER_DISCOUNT + charged_shipping,
    }


def compute_v2(subtotal, shipping, eligible):
    """v2 payment breakdown, or None when any field breaks the contract.

    `eligible` drives the discount rule; free shipping and the payment total
    stay on the full `subtotal`.
    """
    sub = _as_amount(subtotal)
    ship = _as_amount(shipping)
    base = _as_amount(eligible)
    if sub is None or ship is None or base is None:
        return None
    if base > sub:  # eligible is bounded by the subtotal it belongs to
        return None

    discount = _automatic_discount(base)
    charged_shipping = 0 if sub >= FREE_SHIPPING_THRESHOLD else ship
    return {
        "automatic_discount": discount,
        "voucher_discount": VOUCHER_DISCOUNT,
        "shipping": charged_shipping,
        "total": sub - discount - VOUCHER_DISCOUNT + charged_shipping,
    }


def evaluate_row(element, version):
    """Shape one output element: the breakdown, or `{id, error}` when invalid."""
    if not isinstance(element, dict):
        return {"id": None, "error": INVALID_INPUT}

    order_id = element.get("id")
    if not isinstance(order_id, str):
        return {"id": order_id, "error": INVALID_INPUT}

    if version == VERSION_V2:
        result = compute_v2(element.get("subtotal"), element.get("shipping"), element.get("eligible"))
    else:
        result = compute_v1(element.get("subtotal"), element.get("shipping"))

    if result is None:
        return {"id": order_id, "error": INVALID_INPUT}
    return {"id": order_id, **result}


def evaluate(elements, version):
    """Process every element of a parsed input array; one bad row never stops the rest."""
    if not isinstance(elements, list):
        raise ValueError("input must be a JSON array")
    return [evaluate_row(element, version) for element in elements]
