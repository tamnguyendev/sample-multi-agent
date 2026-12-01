"""Reviewer's tool: does mechanically the steps a reviewer often gets wrong. Writes no file into the repo.

Run from the repo root:
  python roles/review_check.py bundle
      Print git status, git diff, the contents of each new untracked file, and the whole SPEC.md. Everything is read as UTF-8.
  python roles/review_check.py repro "PYTHON CODE"
      Run the code like `python -c`, with the repo directory on sys.path. Print the exit code, stdout and stderr verbatim.
      Paste this block as-is into the "observed" part of a finding.
  python roles/review_check.py repro-test tests.file_name.ClassName.test_name
      Run one test with unittest, printed the same way.
  python roles/review_check.py test
      Run the whole test suite with the project's standard command.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
COMMAND_ERRORS = ("ModuleNotFoundError", "ImportError", "SyntaxError", "IndentationError", "can't open file")


def run(cmd, **kw):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=120, **kw)


def git(*a):
    return run(["git", "-c", "core.quotepath=off", *a]).stdout


def bundle():
    print("=== git status --short")
    status = git("status", "--short", "--untracked-files=all")
    print(status)
    print("=== git diff")
    print(git("diff"))
    for line in status.splitlines():
        if line.startswith("??"):
            name = line[3:].strip()
            if "__pycache__" in name or name.endswith(".pyc"):
                continue
            print(f"=== new untracked file: {name}")
            print((ROOT / name).read_text(encoding="utf-8", errors="replace"))
    print("=== SPEC.md (the whole spec, including the other tasks)")
    print((ROOT / "SPEC.md").read_text(encoding="utf-8", errors="replace"))


def print_result(shown_command, r):
    print(f"COMMAND: {shown_command}")
    print(f"EXIT CODE: {r.returncode}")
    print("STDOUT:")
    print(r.stdout.rstrip() or "(empty)")
    print("STDERR:")
    print(r.stderr.rstrip() or "(empty)")
    if any(x in r.stderr for x in COMMAND_ERRORS):
        print("WARNING: the error may come from the command itself (import, syntax), not from the code under review. "
              "Fix the command and run it again; do not use this result as evidence.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    action = sys.argv[1]
    if action == "bundle":
        bundle()
    elif action == "repro" and len(sys.argv) == 3:
        print_result(f'python -c "{sys.argv[2]}"', run([sys.executable, "-c", sys.argv[2]]))
    elif action == "repro-test" and len(sys.argv) == 3:
        print_result(f"python -m unittest {sys.argv[2]}", run([sys.executable, "-m", "unittest", sys.argv[2]]))
    elif action == "test":
        r = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"])
        print_result("python -m unittest discover -s tests -t . -q", r)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
