import os
import tempfile
import unittest

from expense_book import logic, store
from tests.test_cli import run


class FilterCategory(unittest.TestCase):
    def setUp(self):
        self.expenses = []
        logic.add_expense(self.expenses, "2025-02-01", 2000, "noodles", "eating out")
        logic.add_expense(self.expenses, "2025-01-01", 1000, "bus ticket", "getting around")
        logic.add_expense(self.expenses, "2025-01-10", 3000, "rice", "eating out")

    def test_filter_and_sort(self):
        self.assertEqual([e["note"] for e in logic.list_expenses(self.expenses, "eating out")], ["rice", "noodles"])

    def test_filter_strips_whitespace(self):
        self.assertEqual([e["note"] for e in logic.list_expenses(self.expenses, "  eating out ")], ["rice", "noodles"])

    def test_no_filter_returns_everything(self):
        self.assertEqual([e["note"] for e in logic.list_expenses(self.expenses)], ["bus ticket", "rice", "noodles"])

    def test_no_match(self):
        self.assertEqual(logic.list_expenses(self.expenses, "missing"), [])
        self.assertEqual(logic.list_expenses([], "eating out"), [])

    def test_cli_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d.json")
            store.save(path, self.expenses)
            code, out, err = run(path, "list", "--category", "getting around")
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            self.assertEqual(len(out.splitlines()), 1)
            self.assertIn("bus ticket", out)
            code, out, _ = run(path, "list")
            self.assertEqual(len(out.splitlines()), 3)
