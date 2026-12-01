"""The calculation part of the expense book: no printing, no file access."""
import datetime


class DataError(ValueError):
    """The user entered invalid data."""


def add_expense(expenses, date, amount, note="", category="other"):
    """Append one expense to `expenses` (in place) and return the new entry."""
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise DataError("Date must be YYYY-MM-DD.")
    entry = {
        "date": date,
        "amount": int(amount),
        "note": note,
        "category": category.strip().lower(),
    }
    expenses.append(entry)
    return entry


def list_expenses(expenses, category=None):
    """Return the expenses in the given category if any, oldest date first."""
    if category is not None:
        category = category.strip().lower()
        expenses = [e for e in expenses if e.get("category", "other").strip().lower() == category]
    return sorted(expenses, key=lambda e: e["date"])


def monthly_totals(expenses):
    """Return a dict {"YYYY-MM": total amount}."""
    totals = {}
    for e in expenses:
        month = e["date"][:7]
        totals[month] = totals.get(month, 0) + e["amount"]
    return dict(sorted(totals.items()))
