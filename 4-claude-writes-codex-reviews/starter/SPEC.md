# Spec: module `split_bill.py` (group bill splitting, VND)

Every amount is an integer number of VND. Do not use `float` for money. Python standard library only.
Every input error raises `ValueError` (never let `ZeroDivisionError`, `KeyError`, ... escape).

## 1. `split_even(total, people) -> dict[str, int]`

- `total`: integer >= 0. Negative raises `ValueError`.
- `people`: list of names (strings), non-empty, no duplicate names. Empty or duplicated raises `ValueError`.
- Everyone receives `total // n` (n is the number of people). The remainder `r = total % n` is handed out 1 VND at a time to the
  **first `r` people in the list**.
- The returned values sum to exactly `total`. The dict's key order follows the order in `people`.

Example: `split_even(10, ["Ann", "Ben", "Cat"])` -> `{"Ann": 4, "Ben": 3, "Cat": 3}`.

## 2. `split_by_weight(total, weights) -> dict[str, int]`

- `total`: integer >= 0. Negative raises `ValueError`.
- `weights`: dict of name -> integer weight >= 0. An empty dict, a negative weight, or a total weight of 0 raises `ValueError`.
- Let W be the sum of the weights. Everyone first receives the whole part `total * w // W`.
- The VND still missing (`total` minus the sum of the whole parts) are handed out 1 at a time, in order of the **largest
  fractional part** (the fractional part is `total * w % W`). On equal fractional parts, whoever comes first in `weights` goes first.
- The returned values sum to exactly `total`. Key order follows `weights`.

Example: `split_by_weight(10, {"Ann": 1, "Ben": 2, "Cat": 3})`: whole parts 1, 3, 5 (sum 9), fractional parts 4, 2, 0 ->
the leftover VND goes to Ann -> `{"Ann": 2, "Ben": 3, "Cat": 5}`.

## 3. `service_fee(subtotal, percent) -> int`

- `subtotal`: integer >= 0. Negative raises `ValueError`.
- `percent`: integer from 0 to 20, **0 and 20 included**. Outside that range raises `ValueError`.
- Fee = `subtotal * percent / 100`, rounded to the nearest multiple of 1,000 VND; **exactly half (500 VND) rounds up**.
  Examples: raw fee 2,500 -> 3,000; 2,499 -> 2,000; 3,500 -> 4,000; 1,500 -> 2,000.

## 4. `bill(items, fee_percent, people) -> dict[str, int]`

- `people`: as in `split_even` (non-empty, no duplicates).
- `items`: list of items, each a dict `{"name": str, "price": int, "qty": int, "eaters": list[str] | None}`.
  - `price` >= 0, `qty` >= 1; otherwise `ValueError`.
  - `eaters` of `None` means everyone in `people` shares the item. An empty `eaters`, or a name not in `people`,
    raises `ValueError`.
- An item's amount = `price * qty`, split evenly among the people who ate it with `split_even` (in the order of `eaters`,
  or the order of `people` when `eaters` is `None`).
- Service fee = `service_fee(total of all item amounts, fee_percent)`, split among everyone with `split_by_weight`, using each
  person's item amount as the weight. If the total of the item amounts is 0, the fee is 0.
- Result: a dict in the order of `people`, value = that person's item amount + their share of the fee. A person who ate nothing is
  still present, with value 0. The values sum to the total of the item amounts + the fee.
- You must **not modify** `items`, the item dicts inside it, or `people` as passed in by the caller.
