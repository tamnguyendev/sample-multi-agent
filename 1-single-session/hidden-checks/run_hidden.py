"""Run the hidden check suite on a repo: python -I run_hidden.py <repo dir>. Prints the score per task."""
import collections
import importlib.util
import io
import os
import sys
import unittest

repo = os.path.abspath(sys.argv[1])
sys.path.insert(0, repo)
os.chdir(repo)
spec = importlib.util.spec_from_file_location("test_hidden", os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_hidden.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class Result(unittest.TextTestResult):
    pass


suite = unittest.defaultTestLoader.loadTestsFromModule(mod)
total = collections.Counter()
broken = collections.Counter()


def flatten(suite_):
    for t in suite_:
        if isinstance(t, unittest.TestSuite):
            yield from flatten(t)
        else:
            yield t


for t in flatten(suite):
    total[type(t).__name__] += 1
res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0, resultclass=Result).run(suite)
for t, _ in res.failures + res.errors:
    broken[type(t).__name__] += 1
passed = 0
count = 0
for name in sorted(total):
    ok = total[name] - broken[name]
    passed += ok
    count += total[name]
    print(f"{name}: {ok}/{total[name]}")
print(f"TOTAL: {passed}/{count}")
for t, tb in res.failures + res.errors:
    print("---", t.id())
    print(tb.strip().splitlines()[-1])
sys.exit(0 if passed == count else 1)
