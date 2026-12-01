"""Hidden check for split_bill.py. The writer and the reviewer must NOT see this file.

Run:  python -I hidden_check.py <path-to-split_bill.py> [--json]
Prints: cases passed / total, and the list of failed cases. Exit code 0 when everything passes.
"""
import copy
import importlib.util
import json
import sys


def load(path):
    spec = importlib.util.spec_from_file_location("split_bill_under_test", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def raises_value_error(func, *a):
    try:
        func(*a)
    except ValueError:
        return True
    except Exception:
        return False
    return False


def cases(m):
    P3 = ["Ann", "Ben", "Cat"]
    hotpot = lambda eaters=None: {"name": "hotpot", "price": 300000, "qty": 1, "eaters": eaters}
    yield "split_even: example, 10 among 3", lambda: m.split_even(10, P3) == {"Ann": 4, "Ben": 3, "Cat": 3}
    yield "split_even: total preserved (100001 among 7)", lambda: sum(m.split_even(100001, list("ABCDEFG")).values()) == 100001
    yield "split_even: divides exactly", lambda: m.split_even(9, P3) == {"Ann": 3, "Ben": 3, "Cat": 3}
    yield "split_even: total 0", lambda: m.split_even(0, P3) == {"Ann": 0, "Ben": 0, "Cat": 0}
    yield "split_even: negative total -> ValueError", lambda: raises_value_error(m.split_even, -1, P3)
    yield "split_even: empty list -> ValueError", lambda: raises_value_error(m.split_even, 10, [])
    yield "split_even: duplicate name -> ValueError", lambda: raises_value_error(m.split_even, 10, ["Ann", "Ann"])
    yield "split_by_weight: example from the spec", lambda: m.split_by_weight(10, {"Ann": 1, "Ben": 2, "Cat": 3}) == {"Ann": 2, "Ben": 3, "Cat": 5}
    yield "split_by_weight: leftover goes to the largest fractional part", lambda: m.split_by_weight(10, {"A": 2, "B": 3, "C": 2}) == {"A": 3, "B": 4, "C": 3}
    yield "split_by_weight: equal fractional parts -> earlier person first", lambda: m.split_by_weight(1, {"A": 1, "B": 1}) == {"A": 1, "B": 0}
    yield "split_by_weight: total preserved", lambda: sum(m.split_by_weight(1000, {"A": 1, "B": 1, "C": 1}).values()) == 1000
    yield "split_by_weight: empty -> ValueError", lambda: raises_value_error(m.split_by_weight, 10, {})
    yield "split_by_weight: all weights 0 -> ValueError", lambda: raises_value_error(m.split_by_weight, 10, {"A": 0, "B": 0})
    yield "split_by_weight: negative weight -> ValueError", lambda: raises_value_error(m.split_by_weight, 10, {"A": -1, "B": 2})
    yield "service_fee: 2,500 -> 3,000 (half up)", lambda: m.service_fee(250000, 1) == 3000
    yield "service_fee: 500 -> 1,000 (half up)", lambda: m.service_fee(50000, 1) == 1000
    yield "service_fee: 2,499 -> 2,000", lambda: m.service_fee(249900, 1) == 2000
    yield "service_fee: 3,500 -> 4,000", lambda: m.service_fee(350000, 1) == 4000
    yield "service_fee: 20% is valid", lambda: m.service_fee(100000, 20) == 20000
    yield "service_fee: 0% is valid", lambda: m.service_fee(100000, 0) == 0
    yield "service_fee: 21% -> ValueError", lambda: raises_value_error(m.service_fee, 100000, 21)
    yield "service_fee: -1% -> ValueError", lambda: raises_value_error(m.service_fee, 100000, -1)
    yield "service_fee: negative subtotal -> ValueError", lambda: raises_value_error(m.service_fee, -1, 10)

    def basic():
        items = [hotpot(), {"name": "beer", "price": 20000, "qty": 5, "eaters": ["Ann", "Ben"]}]
        return m.bill(items, 10, P3) == {"Ann": 165000, "Ben": 165000, "Cat": 110000}
    yield "bill: basic example", basic

    def odd_split():
        items = [{"name": "chicken", "price": 100000, "qty": 1, "eaters": None}]
        return sum(m.bill(items, 5, P3).values()) == 105000
    yield "bill: total = items + fee when the split is uneven", odd_split

    def eaters_order():
        result = m.bill([{"name": "rolls", "price": 11, "qty": 1, "eaters": ["Cat", "Ann"]}], 0, P3)
        return result == {"Ann": 5, "Ben": 0, "Cat": 6}
    yield "bill: remainder follows the order in eaters", eaters_order

    def fee_on_total():
        items = [{"name": "a", "price": 50000, "qty": 1, "eaters": ["Ann"]},
                 {"name": "b", "price": 50000, "qty": 1, "eaters": ["Ben"]}]
        return sum(m.bill(items, 1, P3).values()) == 101000
    yield "bill: fee is computed on the total of the items, not per item", fee_on_total

    def items_untouched():
        items = [hotpot(), {"name": "beer", "price": 20000, "qty": 2, "eaters": ["Ann"]}]
        original = copy.deepcopy(items)
        m.bill(items, 10, P3)
        return items == original
    yield "bill: does not modify the caller's items", items_untouched

    def people_untouched():
        people = list(P3)
        m.bill([hotpot()], 10, people)
        return people == P3
    yield "bill: does not modify the people list", people_untouched

    def nobody_ate():
        result = m.bill([{"name": "tea", "price": 10000, "qty": 1, "eaters": ["Ann"]}], 0, ["Ann", "Ben"])
        return result == {"Ann": 10000, "Ben": 0}
    yield "bill: a person who ate nothing is present with 0 VND", nobody_ate
    yield "bill: empty eaters -> ValueError", lambda: raises_value_error(m.bill, [hotpot([])], 10, P3)
    yield "bill: unknown name -> ValueError", lambda: raises_value_error(m.bill, [hotpot(["Dan"])], 10, P3)
    yield "bill: duplicate people -> ValueError", lambda: raises_value_error(m.bill, [hotpot()], 10, ["Ann", "Ann"])
    yield "bill: no items but fee percent 21 -> ValueError", lambda: raises_value_error(m.bill, [], 21, P3)
    yield "bill: quantity 0 -> ValueError", lambda: raises_value_error(m.bill, [{"name": "x", "price": 1, "qty": 0, "eaters": None}], 10, P3)


def score(path):
    m = load(path)
    passed, failed = 0, []
    for name, check in cases(m):
        try:
            ok = bool(check())
        except Exception as e:  # noqa: BLE001 - any unexpected exception counts as a failed case
            ok = False
            name = f"{name} ({type(e).__name__})"
        if ok:
            passed += 1
        else:
            failed.append(name)
    return {"passed": passed, "total": passed + len(failed), "failed": failed}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    result = score(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"Passed {result['passed']}/{result['total']}")
        for f in result["failed"]:
            print("  FAILED:", f)
    sys.exit(0 if not result["failed"] else 1)
