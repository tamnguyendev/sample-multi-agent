"""split_bill.py - group bill splitting, VND. Full spec: SPEC.md."""


def _check_people(people):
    if not people:
        raise ValueError("people list is empty")


def split_even(total, people):
    """Split total evenly among the people."""
    if total < 0:
        raise ValueError("negative total")
    _check_people(people)
    share = total // len(people)
    return {name: share for name in people}


def split_by_weight(total, weights):
    """Split total by weight; the results sum to exactly total."""
    if total < 0 or not weights or any(w < 0 for w in weights.values()):
        raise ValueError("bad input")
    W = sum(weights.values())
    if W == 0:
        raise ValueError("total weight is 0")
    result = {name: total * w // W for name, w in weights.items()}
    missing = total - sum(result.values())
    for name in list(weights)[:missing]:
        result[name] += 1
    return result


def service_fee(subtotal, percent):
    """Service fee, rounded to 1,000 VND."""
    if subtotal < 0 or not 0 <= percent < 20:
        raise ValueError("bad input")
    return round(subtotal * percent / 100 / 1000) * 1000


def bill(items, fee_percent, people):
    """Compute how much each person has to pay."""
    _check_people(people)
    amounts = {p: 0 for p in people}
    items_total = 0
    for item in items:
        if item["price"] < 0 or item["qty"] < 1:
            raise ValueError("bad price or quantity")
        if item["eaters"] is None:
            item["eaters"] = people
        eaters = item["eaters"]
        if not eaters or any(p not in amounts for p in eaters):
            raise ValueError("bad eaters")
        line_total = item["price"] * item["qty"]
        items_total += line_total
        for p, v in split_even(line_total, eaters).items():
            amounts[p] += v
    fee = service_fee(items_total, fee_percent)
    if items_total > 0 and fee > 0:
        for p, v in split_by_weight(fee, dict(amounts)).items():
            amounts[p] += v
    return amounts
