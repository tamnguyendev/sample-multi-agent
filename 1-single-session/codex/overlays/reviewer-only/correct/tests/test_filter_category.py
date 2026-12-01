import copy
import os
import tempfile
import unittest

from expense_book import logic, store
from tests.test_cli import run


class FilterCategory(unittest.TestCase):
    def setUp(self):
        self.expenses = [
            {"date": "2025-02-01", "amount": 2000, "note": "noodles", "category": "  EATING OUT  "},
            {"date": "2025-01-01", "amount": 1000, "note": "old"},
            {"date": "2025-01-10", "amount": 3000, "note": "rice", "category": "eating out"},
        ]

    def test_filter_normalizes_both_sides_and_sorts(self):
        before = copy.deepcopy(self.expenses)
        result = logic.list_expenses(self.expenses, " Eating Out ")
        self.assertEqual([e["note"] for e in result], ["rice", "noodles"])
        self.assertEqual(self.expenses, before)

    def test_no_filter_returns_everything_by_date(self):
        self.assertEqual([e["note"] for e in logic.list_expenses(self.expenses)], ["old", "rice", "noodles"])

    def test_old_entries_count_as_other(self):
        self.assertEqual([e["note"] for e in logic.list_expenses(self.expenses, " OTHER ")], ["old"])

    def test_no_match_and_empty_list(self):
        self.assertEqual(logic.list_expenses(self.expenses, "getting around"), [])
        self.assertEqual(logic.list_expenses([], "other"), [])

    def test_cli_filter_and_no_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d.json")
            store.save(path, self.expenses)
            code, out, err = run(path, "list", "--category", " EATING OUT ")
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            lines = out.splitlines()
            self.assertEqual(len(lines), 2)
            self.assertIn("rice", lines[0])
            self.assertIn("noodles", lines[1])
            code, out, _ = run(path, "list", "--category", " OTHER ")
            self.assertEqual(code, 0)
            self.assertEqual(len(out.splitlines()), 1)
            self.assertIn("old", out)
            code, out, _ = run(path, "list", "--category", "getting around")
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            code, out, _ = run(path, "list")
            self.assertEqual(code, 0)
            self.assertEqual(len(out.splitlines()), 3)
