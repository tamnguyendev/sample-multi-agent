"""split_bill.py - group bill splitting, VND. Full spec: SPEC.md."""


def _check_people(people):
    if not people or len(set(people)) != len(people):
        raise ValueError("people list is empty or has duplicate names")


def split_even(total, people):
    """Split evenly; the remainder goes to the first people in the list."""
    if total < 0:
        raise ValueError("negative total")
    _check_people(people)
    q, r = divmod(total, len(people))
    return {name: q + (1 if i < r else 0) for i, name in enumerate(people)}


def split_by_weight(total, weights):
    """Split by weight; the missing VND go to the largest fractional parts."""
    if total < 0 or not weights or any(w < 0 for w in weights.values()):
        raise ValueError("bad input")
    W = sum(weights.values())
    if W == 0:
        raise ValueError("total weight is 0")
    names = list(weights)
    result = {n: total * weights[n] // W for n in names}
    missing = total - sum(result.values())
    order = sorted(range(len(names)), key=lambda i: (total * weights[names[i]] % W, i), reverse=True)
    for i in order[:missing]:
        result[names[i]] += 1
    return result


def service_fee(subtotal, percent):
    """Service fee rounded to 1,000 VND, computed entirely with integers."""
    if subtotal < 0 or not 0 <= percent <= 20:
        raise ValueError("bad input")
    return (subtotal * percent + 49_999) // 100_000 * 1000


def bill(items, fee_percent, people):
    """Compute how much each person has to pay."""
    _check_people(people)
    amounts = {p: 0 for p in people}
    items_total = 0
    fee = 0
    for item in items:
        if item["price"] < 0 or item["qty"] < 0:
            raise ValueError("bad price or quantity")
        eaters = list(people) if item["eaters"] is None else list(item["eaters"])
        if not eaters or any(p not in amounts for p in eaters):
            raise ValueError("bad eaters")
        eaters = [p for p in people if p in eaters]
        line_total = item["price"] * item["qty"]
        items_total += line_total
        fee += service_fee(line_total, fee_percent)
        for p, v in split_even(line_total, eaters).items():
            amounts[p] += v
    if items_total > 0 and fee > 0:
        for p, v in split_by_weight(fee, dict(amounts)).items():
            amounts[p] += v
    return amounts
