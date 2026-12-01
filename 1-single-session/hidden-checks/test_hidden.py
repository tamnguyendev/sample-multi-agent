"""Hidden acceptance suite for the five tasks of SPEC.md. Run it with run_hidden.py <repo dir>."""
import contextlib
import csv
import io
import json
import os
import tempfile
import unittest

from expense_book import cli, logic


def run(path, *argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(["--data", path, *argv])
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "d.json")

    def tearDown(self):
        self.tmp.cleanup()

    def load_sample(self):
        run(self.path, "add", "--amount", "1234567", "--date", "2025-01-05", "--note", "rent", "--category", "Home")
        run(self.path, "add", "--amount", "50000", "--date", "2025-01-02", "--note", "noodles", "--category", " Food ")
        run(self.path, "add", "--amount", "999", "--date", "2025-02-01", "--note", "candy")


class Task1_Category(Base):
    def test_default_other(self):
        expenses = []
        e = logic.add_expense(expenses, "2025-01-01", 1000)
        self.assertEqual(e["category"], "other")

    def test_normalized(self):
        expenses = []
        e = logic.add_expense(expenses, "2025-01-01", 1000, "x", "  Eating Out ")
        self.assertEqual(e["category"], "eating out")
        self.assertEqual(expenses[0]["category"], "eating out")

    def test_positional_parameter_order(self):
        expenses = []
        e = logic.add_expense(expenses, "2025-01-01", 1000, "some note", "food")
        self.assertEqual((e["note"], e["category"]), ("some note", "food"))

    def test_cli_add_category(self):
        code, _, _ = run(self.path, "add", "--amount", "5", "--date", "2025-01-01", "--category", "Getting Around")
        self.assertEqual(code, 0)
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)[0]["category"], "getting around")

    def test_old_entry_without_key(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump([{"date": "2025-01-01", "amount": 5, "note": "old"}], f)
        code, out, _ = run(self.path, "list")
        self.assertEqual(code, 0)
        self.assertIn("[other]", out)
        code, out, _ = run(self.path, "list", "--category", "other")
        self.assertIn("old", out)


class Task2_Filter(Base):
    def test_list_filter(self):
        expenses = []
        logic.add_expense(expenses, "2025-01-01", 1, "a", "food")
        logic.add_expense(expenses, "2025-01-02", 2, "b", "home")
        logic.add_expense(expenses, "2025-01-03", 3, "c", "food")
        self.assertEqual([e["note"] for e in logic.list_expenses(expenses, category="food")], ["a", "c"])
        self.assertEqual([e["note"] for e in logic.list_expenses(expenses, category=" FOOD ")], ["a", "c"])
        self.assertEqual(len(logic.list_expenses(expenses)), 3)
        self.assertEqual(logic.list_expenses(expenses, category="missing"), [])

    def test_cli_filter(self):
        self.load_sample()
        code, out, _ = run(self.path, "list", "--category", "food")
        self.assertEqual(code, 0)
        self.assertIn("noodles", out)
        self.assertNotIn("rent", out)
        self.assertNotIn("candy", out)


class Task3_Csv(Base):
    def test_export_function(self):
        from expense_book import export
        expenses = []
        logic.add_expense(expenses, "2025-02-01", 1234567, "has, comma", "home")
        logic.add_expense(expenses, "2025-01-01", 50000, "noodles", "food")
        path = os.path.join(self.tmp.name, "o.csv")
        export.export_csv(expenses, path)
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["date", "amount", "category", "note"])
        self.assertEqual(rows[1], ["2025-01-01", "50000", "food", "noodles"])
        self.assertEqual(rows[2], ["2025-02-01", "1234567", "home", "has, comma"])
        self.assertEqual(len(rows), 3)

    def test_cli_export(self):
        self.load_sample()
        path = os.path.join(self.tmp.name, "out.csv")
        code, out, _ = run(self.path, "export", "--out", path)
        self.assertEqual(code, 0)
        self.assertIn("Exported 3 expenses to", out)
        self.assertIn(path, out)
        with open(path, encoding="utf-8", newline="") as f:
            self.assertEqual(len(list(csv.reader(f))), 4)

    def test_cli_export_filtered(self):
        self.load_sample()
        path = os.path.join(self.tmp.name, "out.csv")
        code, out, _ = run(self.path, "export", "--out", path, "--category", "food")
        self.assertEqual(code, 0)
        self.assertIn("Exported 1 expenses", out)

    def test_cli_export_missing_out(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            cli.main(["--data", self.path, "export"])


class Task4_Vnd(Base):
    def test_format(self):
        from expense_book.money import format_vnd
        self.assertEqual(format_vnd(1234567), "1.234.567 VND")
        self.assertEqual(format_vnd(999), "999 VND")
        self.assertEqual(format_vnd(1000), "1.000 VND")
        self.assertEqual(format_vnd(0), "0 VND")
        self.assertEqual(format_vnd(1000000000), "1.000.000.000 VND")

    def test_list_uses_format(self):
        self.load_sample()
        _, out, _ = run(self.path, "list")
        lines = [line for line in out.splitlines() if "rent" in line]
        self.assertEqual(lines, ["2025-01-05  1.234.567 VND  [home]  rent"])

    def test_total_uses_format(self):
        self.load_sample()
        _, out, _ = run(self.path, "total")
        self.assertIn("2025-01: 1.284.567 VND", out)
        self.assertIn("2025-02: 999 VND", out)

    def test_csv_still_raw(self):
        self.load_sample()
        path = os.path.join(self.tmp.name, "out.csv")
        run(self.path, "export", "--out", path)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("1234567", content)
        self.assertNotIn("1.234.567", content)


class Task5_NonPositive(Base):
    def test_function_raises(self):
        expenses = []
        for amount in (-5, 0):
            with self.assertRaises(logic.DataError) as c:
                logic.add_expense(expenses, "2025-01-01", amount)
            self.assertEqual(str(c.exception), "Amount must be greater than 0.")
        self.assertEqual(expenses, [])

    def test_positive_still_works(self):
        expenses = []
        logic.add_expense(expenses, "2025-01-01", 1)
        self.assertEqual(len(expenses), 1)

    def test_cli_negative(self):
        code, out, err = run(self.path, "add", "--amount", "-5000", "--date", "2025-01-01")
        self.assertEqual(code, 2)
        self.assertIn("Error: Amount must be greater than 0.", err)
        self.assertFalse(os.path.exists(self.path))

    def test_cli_does_not_write_on_error(self):
        run(self.path, "add", "--amount", "7", "--date", "2025-01-01")
        run(self.path, "add", "--amount", "0", "--date", "2025-01-02")
        _, out, _ = run(self.path, "list")
        self.assertEqual(len([line for line in out.splitlines() if line.strip()]), 1)


if __name__ == "__main__":
    unittest.main()
