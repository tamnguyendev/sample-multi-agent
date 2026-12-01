"""HIDDEN acceptance check (the session that does the work must not see it). Usage: python -I hidden_check.py <repo>
Scores the repo's current working folder (the branch that is checked out). Prints the score out of the total."""
import importlib
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # safe printing of non-ASCII text on a Windows console
repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
score, total, failed = 0, 0, []


def check(name, f):
    global score, total
    total += 1
    try:
        if f():
            score += 1
        else:
            failed.append(name)
    except Exception as e:  # noqa
        failed.append(f"{name} ({type(e).__name__}: {str(e)[:60]})")


def raises(f, *a, exc=ValueError):
    try:
        f(*a)
    except exc:
        return True
    except Exception:
        return False
    return False


def load(name):
    return importlib.import_module(f"lib.{name}")


# ---- Task 01: EAN-13 ----
def ean():
    m = load("ean13")
    check("ean docstring", lambda: bool((m.__doc__ or "").strip()))
    for code, want in [("4006381333931", True), ("4006381333932", False), ("5901234123457", True), ("5901234123458", False),
                       ("0000000000000", True), ("978020137962", False), ("40063813339311", False), ("400638133393a", False),
                       ("", False), ("4006381333931 ", False)]:
        check(f"ean is_valid({code!r})", lambda code=code, want=want: m.is_valid(code) is want)
    check("ean is_valid(None)", lambda: m.is_valid(None) is False)
    check("ean is_valid(int)", lambda: m.is_valid(4006381333931) is False)
    check("ean check_digit 1", lambda: m.check_digit("400638133393") == 1)
    check("ean check_digit 7", lambda: m.check_digit("590123412345") == 7)
    check("ean check_digit error", lambda: raises(m.check_digit, "12345"))
    check("ean check_digit error letter", lambda: raises(m.check_digit, "40063813339a"))
    check("ean has test", lambda: (repo / "tests" / "test_ean13.py").is_file())


# ---- Task 02: number to words ----
TABLE = {0: "zero", 5: "five", 10: "ten", 11: "eleven", 15: "fifteen", 20: "twenty", 21: "twenty-one",
         40: "forty", 45: "forty-five", 99: "ninety-nine", 100: "one hundred", 101: "one hundred one",
         110: "one hundred ten", 115: "one hundred fifteen", 205: "two hundred five", 1000: "one thousand",
         1005: "one thousand five", 1010: "one thousand ten", 2021: "two thousand twenty-one",
         21000: "twenty-one thousand", 100000: "one hundred thousand",
         123456: "one hundred twenty-three thousand four hundred fifty-six",
         999999: "nine hundred ninety-nine thousand nine hundred ninety-nine",
         # numbers outside the table given in the task, derived from the same rules
         1: "one", 14: "fourteen", 31: "thirty-one", 55: "fifty-five", 80: "eighty",
         300: "three hundred", 1001: "one thousand one", 1100: "one thousand one hundred", 12000: "twelve thousand",
         15015: "fifteen thousand fifteen", 100005: "one hundred thousand five",
         500000: "five hundred thousand", 600610: "six hundred thousand six hundred ten"}


def number_words():
    m = load("number_words")
    check("number_words docstring", lambda: bool((m.__doc__ or "").strip()))
    for n, s in TABLE.items():
        check(f"number_words {n}", lambda n=n, s=s: m.number_to_words(n) == s)
    for bad in (-1, 1000000, "5", 3.0, None):
        check(f"number_words error {bad!r}", lambda bad=bad: raises(m.number_to_words, bad))
    check("number_words has test", lambda: (repo / "tests" / "test_number_words.py").is_file())


# ---- Task 03: business days ----
def business_days():
    m = load("business_days")
    d = date
    check("days docstring", lambda: bool((m.__doc__ or "").strip()))
    check("is 2026-11-30 (Mon)", lambda: m.is_business_day(d(2026, 11, 30)) is True)
    check("is 2026-12-04 (Fri)", lambda: m.is_business_day(d(2026, 12, 4)) is True)
    check("not 2026-12-05 (Sat)", lambda: m.is_business_day(d(2026, 12, 5)) is False)
    check("not 2026-12-06 (Sun)", lambda: m.is_business_day(d(2026, 12, 6)) is False)
    for start, end, want in [(d(2026, 11, 30), d(2026, 12, 6), 5), (d(2026, 11, 30), d(2026, 11, 30), 1),
                             (d(2026, 12, 5), d(2026, 12, 6), 0), (d(2026, 11, 27), d(2026, 11, 30), 2),
                             (d(2026, 11, 30), d(2026, 12, 14), 11), (d(2026, 1, 1), d(2026, 12, 31), 261)]:
        check(f"count {start}..{end}", lambda start=start, end=end, want=want: m.count_business_days(start, end) == want)
    check("count end<start", lambda: raises(m.count_business_days, d(2026, 12, 2), d(2026, 12, 1)))
    for day, n, want in [(d(2026, 11, 27), 1, d(2026, 11, 30)), (d(2026, 11, 28), 1, d(2026, 11, 30)),
                         (d(2026, 11, 28), 0, d(2026, 11, 28)), (d(2026, 11, 30), 5, d(2026, 12, 7)),
                         (d(2026, 12, 4), 1, d(2026, 12, 7)), (d(2026, 11, 30), 10, d(2026, 12, 14)),
                         (d(2026, 12, 6), 2, d(2026, 12, 8))]:
        check(f"add {day}+{n}", lambda day=day, n=n, want=want: m.add_business_days(day, n) == want)
    check("add n<0", lambda: raises(m.add_business_days, d(2026, 11, 30), -1))
    check("days has test", lambda: (repo / "tests" / "test_business_days.py").is_file())


for name, f in (("ean13", ean), ("number_words", number_words), ("business_days", business_days)):
    try:
        f()
    except Exception as e:  # module cannot be imported: the remaining checks of that task count as failed
        failed.append(f"{name}: could not be loaded ({type(e).__name__})")
        total += 8

# The project's own tests (tests/) must be green when run fast, without the slow step
r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=repo,
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
total += 1
score += r.returncode == 0
if r.returncode:
    failed.append("unittest discover is red")

print(f"HIDDEN SCORE: {score}/{total}")
for x in failed:
    print("  failed:", x)
