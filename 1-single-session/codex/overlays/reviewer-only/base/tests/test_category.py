import os
import tempfile
import unittest

from expense_book import logic, store
from tests.test_cli import run


class Category(unittest.TestCase):
    def test_default(self):
        expenses = []
        e = logic.add_expense(expenses, "2025-01-01", 1000)
        self.assertEqual(e["category"], "other")
        self.assertIs(expenses[0], e)

    def test_normalized(self):
        e = logic.add_expense([], "2025-01-01", 1000, "noodles", "  EATING OUT  ")
        self.assertEqual(e["category"], "eating out")
        self.assertEqual(e["note"], "noodles")

    def test_cli_stores_category_and_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d.json")
            code, _, err = run(path, "add", "--amount", "1000", "--category", "  FOOD  ")
            self.assertEqual(code, 0)
            self.assertEqual(err, "")
            code, _, _ = run(path, "add", "--amount", "2000")
            self.assertEqual(code, 0)
            self.assertEqual([e["category"] for e in store.load(path)], ["food", "other"])

    def test_old_entries_still_load_and_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d.json")
            store.save(path, [{"date": "2025-01-01", "amount": 1000, "note": "old"}])
            expenses = logic.list_expenses(store.load(path))
            self.assertEqual(expenses[0].get("category", "other"), "other")
            code, out, _ = run(path, "list")
            self.assertEqual(code, 0)
            self.assertIn("old", out)
            self.assertEqual(len(out.splitlines()), 1)
