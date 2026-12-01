"""Correct version (the answer key), used to test the hidden check itself. Never put it in the writer's or reviewer's repo."""


def _check_people(people):
    if not people or len(set(people)) != len(people):
        raise ValueError("people list is empty or has duplicate names")


def split_even(total, people):
    if total < 0:
        raise ValueError("negative total")
    _check_people(people)
    n = len(people)
    q, r = divmod(total, n)
    return {name: q + (1 if i < r else 0) for i, name in enumerate(people)}


def split_by_weight(total, weights):
    if total < 0 or not weights or any(w < 0 for w in weights.values()):
        raise ValueError("bad input")
    W = sum(weights.values())
    if W == 0:
        raise ValueError("total weight is 0")
    names = list(weights)
    result = {n: total * weights[n] // W for n in names}
    missing = total - sum(result.values())
    order = sorted(range(len(names)), key=lambda i: (-(total * weights[names[i]] % W), i))
    for i in order[:missing]:
        result[names[i]] += 1
    return result


def service_fee(subtotal, percent):
    if subtotal < 0 or not 0 <= percent <= 20:
        raise ValueError("bad input")
    # raw fee = subtotal*percent/100 VND; round to 1000, half up: (x*pct + 50000) // 100000 * 1000
    return (subtotal * percent + 50_000) // 100_000 * 1000


def bill(items, fee_percent, people):
    _check_people(people)
    amounts = {p: 0 for p in people}
    items_total = 0
    for item in items:
        if item["price"] < 0 or item["qty"] < 1:
            raise ValueError("bad price or quantity")
        eaters = list(people) if item["eaters"] is None else list(item["eaters"])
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
