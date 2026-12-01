# Tutorial 2: LEAD + MANY PARALLEL SESSIONS (one git worktree per session)

This is the second of three tutorials about three multi-agent models for Claude Code. You will build a **lead** written in Python that starts several `claude -p` sessions in parallel, each doing one task on its own git branch, then merges the branches and runs the build once.

Written for Windows and PowerShell. You need: Claude Code (logged in), git, Python 3.10 or newer. Every script uses only the standard library.

## 1. What this model is and when to use it

**The lead is not an AI session that stays running.** The lead is a script. It does not "think" and it costs no tokens. It does five mechanical things:

1. Read the task files `tasks\*.md`.
2. For each task: `git worktree add` a separate branch, then start a `claude -p` session inside it. The sessions run **in parallel**.
3. Wait for all of them (with a timeout), then merge each branch into the `integration` branch. On a conflict, record it and skip that branch.
4. Run the heavy build/check (`build.py`) **exactly once** at the end.
5. If the build is red, open **one** fix session on `integration` (at most 2 rounds). Then print a results table.

The key point: **sessions only write code and run quick tests, they do not build.** If the repo has a heavy build (Flutter, C++, packaging...) and every session builds on its own, the builds compete for CPU and the whole batch slows down. If the lead builds once at the end, nothing competes.

```text
            lead.py  (a script, not an AI)
               |
   +-----------+-----------+            git worktree + own branch
   v           v           v
session A  session B  session C         run in parallel, quick tests only
 task-01     task-02     task-03
   |           |           |
   +-----------+-----------+
               v
      merge one by one into integration
               v
      build.py ONCE  --red--> one fix session (at most 2 rounds)
               v
          results table
```

**Use it when:**
- You have several **independent** tasks: each edits different files and they barely depend on each other.
- Each task is big enough (a few minutes or more) that session start-up time does not dominate.
- You need speed, and the repo's build is heavy.

**Do not use it when:**
- Several tasks edit the same area of code (same file, same function). The merge will conflict, and skipping a conflicting branch means losing that work.
- A later task needs the result of an earlier one (B calls a function A writes). Session B cannot see A's code. Do them in sequence instead.
- The tasks are tiny. The measurements in section 8 show that when a task takes only tens of seconds, parallel is barely faster and costs more.

## 2. Preparation

```powershell
where.exe claude
git --version
python --version
```

When it finishes you should see a path to `claude` (it may be `claude.exe` or `claude.cmd`), a git version, and Python 3.10 or newer. If `where.exe claude` prints nothing, find the file and edit the `CLAUDE = ...` line in `lead.py` (section 4).

Create a working folder (change the path to suit your machine):

```powershell
mkdir C:\lab\2-parallel-sessions
cd C:\lab\2-parallel-sessions
mkdir starter\tasks, starter\lib, starter\tests
```

The Windows console may not print non-ASCII characters through Python by default. The scripts below already set `sys.stdout.reconfigure(encoding="utf-8")`. If you write more scripts, do the same.

## 3. Build the starter project

A small, pure-Python project. Three independent tasks, each one a module in `lib\` and a test file in `tests\`.

```text
starter\
  build.py            heavy build/check (simulated heaviness)
  lead.py             the lead (section 4)
  view.py             follow one session's progress (section 6)
  .gitignore
  lib\__init__.py
  tests\__init__.py
  tasks\01-ean13.md  tasks\02-number-to-words.md  tasks\03-business-days.md
```

Create each file below. Use an editor, or `Set-Content -Encoding utf8`. Make sure the files are saved as UTF-8. (The finished starter is also in this repo under `2-parallel-sessions\starter\`.)

### 3.1. `.gitignore`

```text
__pycache__/
*.pyc
```

### 3.2. The two `__init__.py` files

`lib\__init__.py`:

```python
"""Small library: each module is a separate task."""
```

`tests\__init__.py`: an **empty** file.

```powershell
New-Item starter\tests\__init__.py -ItemType File
```

### 3.3. `build.py`: the heavy build/check

> **Note: the heaviness here is SIMULATED.** A pure-Python project has no real build step. `build.py` runs all the tests, then `time.sleep(30)` to play the role of a slow build step, then checks that each module has a docstring. A `sleep` uses no CPU, so this lesson **cannot reproduce builds competing for CPU**. It only reproduces "the build takes 30 seconds, and should be done once". To try something heavier: `$env:BUILD_SECONDS = 120`.

````python
"""Heavy build/check for the project (the heaviness is SIMULATED).

A pure-Python project has no real build step, so this file plays the role of a "heavy build":
  1. run every test in tests/;
  2. a slow check: wait BUILD_SECONDS seconds (default 30, SIMULATED with time.sleep), then check that
     every module in lib/ has a module docstring.
Exit 0 = green, non-zero = red.
"""
import importlib
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD_SECONDS = int(os.environ.get("BUILD_SECONDS", "30"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # safe printing of non-ASCII text on a Windows console
    sys.path.insert(0, str(ROOT))
    started = time.time()
    print("[1/2] running all tests", flush=True)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful():
        print("BUILD RED: tests failed")
        return 1

    print(f"[2/2] slow check (simulated {BUILD_SECONDS}s)", flush=True)
    time.sleep(BUILD_SECONDS)  # SIMULATED heaviness: a real build (compile, lint, package) would burn CPU here
    missing = []
    for f in sorted((ROOT / "lib").glob("*.py")):
        if f.stem == "__init__":
            continue
        mod = importlib.import_module(f"lib.{f.stem}")
        if not (mod.__doc__ or "").strip():
            missing.append(f.name)
    if missing:
        print("BUILD RED: modules without a module docstring: " + ", ".join(missing))
        return 2
    print(f"BUILD OK after {time.time() - started:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
````

This file also carries a hidden rule: a module without a module docstring turns the build red. The task prompts do not mention this rule. A session that reads `build.py` will know it; a session that does not may turn the build red, and that is when the fix session at the end has something to do.

### 3.4. The three task prompts

Each task prompt states the **required interface** and **names exactly which files may be edited**. The tasks are independent precisely because each one touches only its own two files (module + test). No two sessions ever edit the same file, so merging does not conflict.

`tasks\01-ean13.md`:

````markdown
# Task 01: EAN-13 barcode check

Write the module `lib/ean13.py` (with a module docstring at the top) and the test `tests/test_ean13.py` (unittest).

Required interface:

- `check_digit(first12: str) -> int`: takes a string of exactly 12 digits and returns the check digit (0-9).
  How to compute it: add the digits at odd positions (1, 3, 5... counted from the left) to 3 times the sum of the
  digits at even positions; check digit = (10 - total % 10) % 10.
- `is_valid(code: str) -> bool`: True if `code` is exactly 13 characters, all digits, and the last digit equals
  `check_digit(code[:12])`. A string of the wrong length, a string containing a non-digit, or a value that is not a
  string returns False (no exception).
- `check_digit` raises `ValueError` if the input is not exactly 12 digits.

Example: `is_valid("4006381333931")` is True; `is_valid("4006381333932")` is False; `check_digit("400638133393")` is 1.

Edit only the two files above.
````

`tasks\02-number-to-words.md`:

````markdown
# Task 02: spell numbers in English

Write the module `lib/number_words.py` (with a module docstring at the top) and the test `tests/test_number_words.py` (unittest).

Required interface: `number_to_words(n: int) -> str`, for 0 <= n <= 999999. Outside that range, or if `n` is not an int, raise `ValueError`.
Lowercase, words separated by a single space, no capital letters, no commas.

Rules: numbers 21 to 99 that are not a multiple of ten use a hyphen between tens and units ("twenty-one", "ninety-nine");
there is no "and" anywhere ("one hundred one", not "one hundred and one"); the teens are irregular words
(eleven, twelve, thirteen, fourteen, fifteen, sixteen, seventeen, eighteen, nineteen); the tens are twenty, thirty,
forty, fifty, sixty, seventy, eighty, ninety (note "forty", not "fourty"); "hundred" and "thousand" are never
pluralized; a group of three digits is spelled out the same way before "thousand" as on its own
("twenty-one thousand"); a zero group is skipped entirely ("one thousand five", not "one thousand zero hundred five").

Answer table:

| number | words |
|---|---|
| 0 | zero |
| 5 | five |
| 10 | ten |
| 11 | eleven |
| 15 | fifteen |
| 20 | twenty |
| 21 | twenty-one |
| 40 | forty |
| 45 | forty-five |
| 99 | ninety-nine |
| 100 | one hundred |
| 101 | one hundred one |
| 110 | one hundred ten |
| 115 | one hundred fifteen |
| 205 | two hundred five |
| 1000 | one thousand |
| 1005 | one thousand five |
| 1010 | one thousand ten |
| 2021 | two thousand twenty-one |
| 21000 | twenty-one thousand |
| 100000 | one hundred thousand |
| 123456 | one hundred twenty-three thousand four hundred fifty-six |
| 999999 | nine hundred ninety-nine thousand nine hundred ninety-nine |

Edit only the two files above.
````

`tasks\03-business-days.md`:

````markdown
# Task 03: business days (Monday to Friday, excluding Saturday and Sunday)

Write the module `lib/business_days.py` (with a module docstring at the top) and the test `tests/test_business_days.py` (unittest).
Use `datetime.date`. Do not consider public holidays.

Required interface:

- `is_business_day(day: date) -> bool`: True if the day is Monday to Friday.
- `count_business_days(start: date, end: date) -> int`: the number of business days from `start` to `end`, counting BOTH ends.
  If `end < start`, raise `ValueError`.
- `add_business_days(day: date, n: int) -> date`: the date after moving forward `n` business days from `day` (n >= 0).
  `n = 0` returns `day` itself (even if `day` is on a weekend). Each step jumps to the next business day.
  `n < 0` raises `ValueError`.

Examples: 2026-11-30 is a Monday. `count_business_days(date(2026,11,30), date(2026,12,6))` is 5;
`add_business_days(date(2026,11,27), 1)` (a Friday) is `date(2026,11,30)`; `add_business_days(date(2026,11,28), 1)` (a Saturday) is `date(2026,11,30)`.

Edit only the two files above.
````

The answer table in task 02 is deliberate: the more checkable examples a prompt contains, the less a session has to guess.

**Why task 02 is trickier than it looks.** Spelling numbers in English has more irregularities than most people expect. The teens (eleven to nineteen) are not built from the digits: "eleven" and "twelve" are unrelated to "one" and "two", and "thirteen" to "nineteen" change their stems ("thir-", "fif-", "eigh-"). The tens have their own irregular spellings too: "forty" (not "fourty"), "twenty", "thirty", "fifty", "eighty". Between 21 and 99 the tens and units are joined by a hyphen ("forty-five"), but there is no hyphen or word between the hundreds and the rest, and no "and" ("one hundred one", where British usage would say "one hundred and one"). Finally, a zero group inside a thousand is skipped completely: 1005 is "one thousand five", and 100000 is "one hundred thousand", with no trailing "zero". A session that writes the obvious loop over digits usually gets several of these wrong on the first try, which is why the answer table includes `11`, `15`, `40`, `101`, `1005` and `1010`.

## 4. Write `lead.py`

Copy the file below as-is into `starter\lead.py`. Section 5 explains each part.

````python
"""lead.py - THE LEAD IS A SCRIPT, not an AI session that stays running.

Flow: read tasks/*.md -> one git worktree + branch per task -> run the `claude -p` sessions in parallel
-> wait for all (with a timeout) -> merge one by one into the `integration` branch -> run build.py ONCE
-> if red, open one fix session on `integration` (at most --fix-rounds rounds) -> print a results table.

Run:  python -I lead.py <repo-folder>
Baseline (one session does all three tasks in sequence and builds itself):  python -I lead.py <repo> --single-session
Standard library only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

# On Windows claude may be claude.exe or claude.cmd: look it up on PATH, otherwise fall back to the bare name.
CLAUDE = shutil.which("claude") or "claude"

RULES = """

=== RULES FOR THIS SESSION ===
- You do ONE task above, in the current folder (its own git worktree). Edit only the files named in the task.
- Write only the code and FAST tests for your module. Run tests with: python -m unittest tests.<test_name> (a few seconds).
- NEVER run build.py (the heavy build is run by the lead once at the end, after merging).
- When done, `git add -A` then `git commit` with a short message. Keep your reply short."""

RULES_SINGLE_SESSION = """

=== RULES ===
Do all three tasks above in order, in the current folder. For each task: write the code + tests, run its own fast tests.
Finally run `python build.py` (heavy, takes tens of seconds), fix the code if it is red until it is green, then `git add -A` and `git commit`."""

children = []  # running claude processes, so we can clean them up if the script stops


def git(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def kill_tree(pid):
    """Kill the whole process TREE by PID (claude also spawns python, bash...). Never kill by name."""
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)


def child_env():
    """Put the lead's Python folder first on PATH so the session's `python` is this same Python."""
    env = dict(os.environ)
    py = Path(sys.executable).parent
    env["PATH"] = f"{py}{os.pathsep}{py / 'Scripts'}{os.pathsep}{env.get('PATH', '')}"
    return env


def session(cwd, prompt, log, a):
    """Run ONE claude -p session, write the stream-json verbatim to `log`, return a dict of measurements."""
    cmd = [CLAUDE, "-p", "--model", a.model, "--output-format", "stream-json", "--verbose",
           "--permission-mode", "acceptEdits", "--allowedTools", "Bash Read Edit Write Glob Grep",
           "--max-budget-usd", str(a.max_usd),
           # Isolation: do not load your USER-level CLAUDE.md/settings (~/.claude); the session sees only the repo's config
           "--setting-sources", "project"]
    st = {"usd": 0.0, "self_builds": 0, "status": "no-result", "seconds": 0.0}
    started = time.time()
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, env=child_env())
    children.append(p)
    p.stdin.write(prompt.encode("utf-8"))  # prompt via stdin: avoids Windows command-line length/character limits
    p.stdin.close()

    def reader():  # read in a separate thread so the timed wait is not blocked by a full pipe
        with open(log, "w", encoding="utf-8") as f:
            for raw in p.stdout:
                line = raw.decode("utf-8", "replace")
                f.write(line)
                f.flush()  # so `Get-Content -Wait` can show progress
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "result":
                    st["usd"] = ev.get("total_cost_usd", 0.0)
                    st["status"] = ev.get("subtype", "?")
                msg = ev.get("message")
                for b in (msg.get("content") if isinstance(msg, dict) and isinstance(msg.get("content"), list) else []):
                    if b.get("type") == "tool_use" and b.get("name") == "Bash" and "build.py" in str(b.get("input")):
                        st["self_builds"] += 1  # count sessions that ran the build even though told not to
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    try:
        p.wait(timeout=a.timeout)
    except subprocess.TimeoutExpired:
        kill_tree(p.pid)
        st["status"] = "timeout"
    t.join(10)
    st["seconds"] = round(time.time() - started, 1)
    return st


def commit_for_session(cwd, message):
    """If a session forgot to commit, the lead commits for it so the work is not lost."""
    if git(cwd, "status", "--porcelain")[1]:
        git(cwd, "add", "-A")
        git(cwd, "commit", "-m", message)


def build(repo, a):
    """Run build.py once. Return (green?, seconds, tail of the log)."""
    started = time.time()
    try:
        r = subprocess.run([sys.executable, "build.py"], cwd=repo, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=a.timeout, env=child_env())
        return r.returncode == 0, round(time.time() - started, 1), (r.stdout + r.stderr)[-3000:]
    except subprocess.TimeoutExpired:
        return False, round(time.time() - started, 1), "build timed out"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--single-session", action="store_true", help="baseline: one session does all three tasks")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--timeout", type=int, default=900, help="timeout per session (seconds)")
    ap.add_argument("--max-usd", type=float, default=1.5, help="budget cap per session (estimated USD)")
    ap.add_argument("--fix-rounds", type=int, default=2)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # safe printing of non-ASCII text on a Windows console
    repo = Path(a.repo).resolve()
    work = repo.parent / (repo.name + ".lead")  # worktrees + logs live next to the repo, outside the git tree
    (work / "log").mkdir(parents=True, exist_ok=True)
    tasks = sorted((repo / "tasks").glob("*.md"))
    t0, table, final = time.time(), [], {}
    try:
        if a.single_session:
            git(repo, "checkout", "-b", "single-session")
            prompt = "\n\n".join(t.read_text(encoding="utf-8") for t in tasks)
            s = session(repo, prompt + RULES_SINGLE_SESSION, work / "log" / "single-session.jsonl", a)
            commit_for_session(repo, "Single session did all three tasks")
            table.append(("single-session", s, "-"))
        else:
            # 1) one worktree + branch per task
            items = []
            for t in tasks:
                branch, wt = f"task-{t.stem}", work / "wt" / t.stem
                code, out = git(repo, "worktree", "add", "-b", branch, str(wt))
                if code:
                    sys.exit(f"worktree add failed: {out}")
                items.append((t, branch, wt))
            # 2) run in parallel: one thread per session, all waited on together
            results = {}

            def run(t, wt):
                prompt = t.read_text(encoding="utf-8") + RULES
                results[t.stem] = session(wt, prompt, work / "log" / f"{t.stem}.jsonl", a)
            threads = [threading.Thread(target=run, args=(t, wt)) for t, _, wt in items]
            [th.start() for th in threads]
            [th.join() for th in threads]
            # 3) merge one by one into `integration`; on conflict, record it and skip that branch
            git(repo, "checkout", "-b", "integration")
            for t, branch, wt in items:
                commit_for_session(wt, f"Lead committed task {t.stem} on its behalf")
                if git(repo, "rev-list", "--count", f"integration..{branch}")[1] == "0":
                    table.append((t.stem, results[t.stem], "NO COMMIT"))
                    continue
                code, out = git(repo, "merge", "--no-ff", "--no-edit", branch)
                if code:
                    files = git(repo, "diff", "--name-only", "--diff-filter=U")[1].replace("\n", ", ")
                    git(repo, "merge", "--abort")
                    table.append((t.stem, results[t.stem], f"CONFLICT: {files or out[-120:]}"))
                else:
                    table.append((t.stem, results[t.stem], "merged"))
        # 4) heavy build ONCE; 5) if red, fix sessions
        green, build_secs, out = build(repo, a)
        final = {"build_seconds": build_secs, "fixes": []}
        for rnd in range(1, a.fix_rounds + 1):
            if green or a.single_session:
                break
            prompt = (f"The full build (python build.py) on the integration branch is RED. Last output:\n{out}\n\n"
                      "Fix the CODE so it goes green (do not delete or weaken tests). Re-run `python build.py` until it is green, then git commit. Keep your reply short.")
            s = session(repo, prompt, work / "log" / f"fix-{rnd}.jsonl", a)
            commit_for_session(repo, f"Lead committed fix round {rnd} on its behalf")
            green, secs2, out = build(repo, a)
            final["fixes"].append((rnd, s["seconds"], s["usd"], green))
            final["build_seconds"] += secs2
        final["green"] = green
        final["total_seconds"] = round(time.time() - t0, 1)
    finally:
        for p in children:  # script stopped midway (Ctrl+C, error): do not leave orphan claude processes
            if p.poll() is None:
                kill_tree(p.pid)
        if not a.single_session:
            for t in tasks:
                git(repo, "worktree", "remove", "--force", str(work / "wt" / t.stem))
    # 6) results table
    total = sum(s["usd"] for _, s, _ in table) + sum(x[2] for x in final.get("fixes", []))
    print(f"\n{'task':<20}{'seconds':>8}{'USD':>8}{'self-build':>11}  merge")
    for name, s, merged in table:
        print(f"{name:<20}{s['seconds']:>8}{s['usd']:>8.3f}{s['self_builds']:>11}  {merged} ({s['status']})")
    for rnd, secs, usd, ok in final.get("fixes", []):
        print(f"{'fix round ' + str(rnd):<20}{secs:>8}{usd:>8.3f}{'':>11}  build after fix: {'GREEN' if ok else 'RED'}")
    print(f"final build: {'GREEN' if final.get('green') else 'RED'} ({final.get('build_seconds')}s)  "
          f"total time: {final.get('total_seconds')}s  total estimated USD: {total:.3f}")
    (work / "result.json").write_text(json.dumps({"table": [(n, s, m) for n, s, m in table], "final": final, "usd": total},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
````

## 5. Each part of `lead.py` explained

**`CLAUDE = shutil.which("claude") or ...`**: on Windows `claude` may be installed as `claude.exe` or `claude.cmd`. `shutil.which` looks it up on PATH. Using the full path means `subprocess` does not need a shell. If you get `FileNotFoundError`, put the full path on this line.

**`RULES`**: four rules appended to the end of every task prompt. The most important is *"NEVER run build.py"*. This rule is a request, not a barrier. The "self-build" column in the results table counts whether a session broke it.

**`session(...)`**: runs one `claude -p` session.
- The flags: `--output-format stream-json --verbose` produces one JSON event per line. `--permission-mode acceptEdits` allows editing files without asking. `--allowedTools "Bash Read Edit Write Glob Grep"` lists the tools that may be used without asking. `-p` is non-interactive, so a tool outside the list is denied rather than showing a prompt.
- `--max-budget-usd` sets a money cap per session.
- `--setting-sources project`: **isolates the session from your user-level `CLAUDE.md` and settings** (`~\.claude`). Section 10 (mistake 1) tells why this flag had to be added.
- The prompt goes through **stdin** instead of a command-line argument: this avoids the Windows limits on command length and odd characters or quotes.
- A **separate thread** (`reader`) reads stdout, writes it verbatim to the log and calls `flush` after every line. Thanks to `flush`, you can follow progress with `Get-Content -Wait` while the session runs. The separate thread also keeps `p.wait(timeout=...)` in the main thread from getting stuck on a full pipe.
- The `result` event has `total_cost_usd`. That is an **estimated** USD figure. If you are on a subscription plan, it is the price at API list rates, not money taken from you.
- After `--timeout` seconds it calls `kill_tree` and records `timeout`.

**`kill_tree(pid)`**: `taskkill /T /F /PID <pid>`. `/T` kills the whole **tree** of children of that process (claude spawns `python`, `bash`...). It kills by PID only, never by name (killing by the name `python.exe` would kill unrelated work of yours). The `finally` block in `main` calls it again for every session still alive, so Ctrl+C or an error midway does not leave orphan sessions.

> **Weakness of `taskkill /T`:** it follows parent-child links. If a grandchild process is already an "orphan" (its parent died first), `/T` cannot find it. A more reliable way on Windows is a **Job Object** with the `KILL_ON_JOB_CLOSE` flag: assign the `claude` process to a job when it is created; every descendant it spawns afterwards is in the job; closing the job makes Windows kill all of them, orphans included. Use `ctypes` to call `CreateJobObjectW`, `SetInformationJobObject` and `AssignProcessToJobObject`. This is exercise 4 at the end. One more note: a process started by a Store-style `python` (`WindowsApps\python.exe`) is outside the job, which is why `child_env()` puts the real Python first on PATH.

**`child_env()`**: puts the folder of the Python that runs `lead.py` first on PATH so the `python` command inside a session is this same Python.

**`main`, step 1 (worktrees):** `git worktree add -b task-01-ean13 <folder>` creates a separate working folder tied to a separate branch, sharing the same `.git` store. The worktrees and logs go in a `<repo-name>.lead\` folder **next to the repo**, outside the git tree, so they do not get mixed into commits.

**Step 2 (parallel):** one `threading.Thread` per session; `join` waits for all. Each session's `cwd` is its own worktree, so they do not step on each other.

**Step 3 (merge):**
- `commit_for_session`: if a session forgot to commit, the lead commits for it so the work is not lost.
- `git rev-list --count integration..<branch>` equal to 0 means the session left no commit. Record `NO COMMIT`.
- `git merge --no-ff --no-edit <branch>`. On failure, take the list of conflicting files (`diff --diff-filter=U`), `merge --abort`, record `CONFLICT` and carry on. Losing one branch is better than blocking the whole batch.

**Step 4 (build once):** `build()` runs `python build.py` exactly once on `integration`.

**Step 5 (fix):** if the build is red, open a session on `integration` itself and give it the tail of the build log. After it fixes, the lead builds again. At most `--fix-rounds` (default 2) rounds. The fix session **is allowed** to run `build.py`: it is the only one.

**`--single-session` mode:** for comparison. One session reads all three prompts, works through them in order and runs `build.py` itself. Branch `single-session`, no worktrees.

**Results table:** task, seconds, estimated USD, the number of Bash commands that mention `build.py` ("self-build"), whether it merged, then the final build. The table is also saved to `<repo-name>.lead\result.json`.

## 6. Run it

Work on a copy, so `starter` stays intact for next time:

```powershell
cd C:\lab\2-parallel-sessions
mkdir runs
Copy-Item -Recurse starter runs\run-1
cd runs\run-1
git init -b main
git add -A
git commit -m "Start"
```

(`runs\` is where your own runs live; it is never committed.)

Run the lead. `-I` is Python's isolated mode (it does not load stray modules from the current folder):

```powershell
python -I lead.py .
```

The lead runs for more than a minute and prints nothing until it finishes. That is normal. **Open a second PowerShell window** to follow progress.

### Follow each session's progress

The logs are in `C:\lab\2-parallel-sessions\runs\run-1.lead\log\`.

```powershell
cd C:\lab\2-parallel-sessions\runs
Get-ChildItem run-1.lead\log
Get-Content run-1.lead\log\02-number-to-words.jsonl -Wait -Tail 3
```

Each line is one JSON event, hard to read. Use `view.py` (a small file, shown below and also saved as `starter\view.py`) to turn each tool call into one line:

````python
"""view.py <log.jsonl>: print each tool call of one session as a single line, and the result line (seconds, USD) at the end.
Works while the session is still running (the log is written line by line)."""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
for line in open(sys.argv[1], encoding="utf-8"):
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    msg = ev.get("message")
    for b in (msg.get("content") if isinstance(msg, dict) and isinstance(msg.get("content"), list) else []):
        if b.get("type") == "tool_use":
            print(f"{b['name']:<6} {str(b.get('input'))[:110]}")
    if ev.get("type") == "result":
        print(f"RESULT: {ev.get('subtype')}, {ev.get('duration_ms', 0) / 1000:.1f}s, "
              f"{ev.get('num_turns')} turns, {ev.get('total_cost_usd', 0):.3f} USD")
````

```powershell
python -I run-1\view.py run-1.lead\log\01-ean13.jsonl
```

When it finishes you should see lines like `Bash {...}`, `Write {...}` and a last line `RESULT: success, 25.6s, 3 turns, 0.095 USD`. If you look before the session is done there is no `RESULT` line yet.

See which worktrees exist:

```powershell
git -C run-1 worktree list
```

### What you should see when it is done

At the end the lead prints a table, for example (numbers from the final run, see section 8):

```text
task                seconds     USD self-build  merge
01-ean13               22.4   0.082          0  merged (success)
02-number-to-words     27.5   0.090          0  merged (success)
03-business-days       31.6   0.108          0  merged (success)
final build: GREEN (30.4s)  total time: 64.5s  total estimated USD: 0.280
```

It passes when:
- All three rows say `merged (success)`, with no `CONFLICT` or `NO COMMIT`.
- The "self-build" column is 0 (the sessions followed the rule).
- `final build: GREEN`.
- Manual check: `git -C run-1 log --oneline --graph` shows three `task-...` branches merged into `integration`; `git -C run-1 branch --show-current` prints `integration`.

One more manual check with the quick tests:

```powershell
cd run-1
python -m unittest discover -s tests -t .
```

Seeing `OK` means it passes.

You can also score the run with the hidden check suite (kept outside the repo, so sessions never see it):

```powershell
cd C:\lab\2-parallel-sessions
python -I hidden-checks\hidden_check.py runs\run-1
```

You should see `HIDDEN SCORE: 83/83`.

## 7. Baseline run: one session does all three tasks

To know whether parallel is worth it, you need something to compare with. Run one session that does all three tasks in sequence and builds on its own:

```powershell
cd C:\lab\2-parallel-sessions
Copy-Item -Recurse starter runs\single-session
cd runs\single-session
git init -b main; git add -A; git commit -m "Start"
python -I lead.py . --single-session
```

When it finishes you should see one `single-session` row, then `final build: GREEN`. The time to compare is the **seconds** column of the `single-session` row (the session already includes its own build). The "total time" in this mode also adds one more build by the lead for checking, so it is larger.

## 8. Measured results

> All measured numbers (times, tokens, USD, scores) come from runs of the original Vietnamese version of this lab (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0, Nov 30 - Dec 1 2026). They were not re-run on this English version, so prompts, identifiers and file names quoted in run excerpts are translated.

Windows 11 machine, model `sonnet`, simulated 30-second build. Same three tasks. The score is the **hidden check score** (the suite `hidden-checks\hidden_check.py`, kept outside the repo and unseen by the sessions; 83 checks: interface, examples outside the answer table, exceptions, a test file exists, the repo's tests are green). The English version of the suite also has 83 checks (the task 02 table and rules were replaced with English ones of similar difficulty); the 83/83 scores below were obtained with the Vietnamese version.

| run | mode | time | estimated USD | hidden score | merge | final build |
|---|---|---|---|---|---|---|
| 1 | parallel | 86.9 s | 0.348 | 83/83 | no conflicts | green |
| 1 | single session | 99.2 s | 0.209 | 83/83 | not applicable | green |
| 2 | parallel | 90.7 s | 0.454 | 83/83 | no conflicts | green |
| 2 | single session | 94.3 s | 0.208 | 83/83 | not applicable | green |
| 3 (final) | parallel | 64.5 s | 0.280 | 83/83 | no conflicts | green |
| 3 (final) | single session | 78.3 s | 0.193 | 83/83 | not applicable | green |

The "single session" time is the session's time (including its own build). The "parallel" time is the whole lead, from creating the worktrees to the end of the final build.

Breakdown of the final run: the slowest session 31.6 s, merging + creating worktrees about 2.5 s, final build 30.4 s. Together 64.5 s.

**Read these numbers honestly:**
- Parallel was **1.04 to 1.21 times** faster than one session, not 1.5 times. At the same time it was **45 to 118% more expensive** (each session reads the repo and loads its own context).
- With three small tasks (each under a minute) and a simulated 30-second build, the build takes nearly half the time in both modes. Parallel can only shorten the coding part (about 48 s in sequence down to about 32 s).
- The 1.5 times advantage once measured on a real Flutter repo came from the builds competing for CPU. A `sleep` does not compete for CPU, so this lesson **cannot reproduce** that advantage. The two measurements do not contradict each other; they measure two different things.
- Quality was equal: all six runs scored 83/83.
- Runs 1 and 2 did not yet isolate user-level settings (see section 10, mistake 1), so their numbers are noisy: the sessions spent a few extra turns reading files outside the project. Only run 3, after adding `--setting-sources project`, is clean. All three are kept so you can see how much runs vary (the same configuration can differ by 20 to 30%).
- Small sample: one configuration, 1 to 3 runs each. Do not treat this as a statistical conclusion.

A usable conclusion: parallel pays off when **the sequential task time is large compared with session start-up time and the shared build**. If the tasks are as small as here, the gain is small and the cost is higher.

Not tested in this lesson: when a real build is CPU-heavy, the merge conflict path, and runs with more than 3 sessions.

## 9. Clean up

`lead.py` runs `git worktree remove` on the worktrees at the end. The branches remain. Clean up by hand:

```powershell
cd C:\lab\2-parallel-sessions\runs\run-1
git worktree list
git branch -D task-01-ean13 task-02-number-to-words task-03-business-days
cd ..
Remove-Item -Recurse -Force run-1.lead
```

If `git worktree list` still shows an extra line (the lead was stopped midway): `git worktree remove --force <path>`, then `git worktree prune`.

Check that no orphan sessions remain: search by command line, not by name.

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*--setting-sources project*' } | Select-Object ProcessId, Name
```

An empty result (or only the PowerShell that is running this command) means clean. If you need to kill one, use `taskkill /T /F /PID <number>`, one PID at a time.

## 10. Common mistakes

1. **The sessions "inherit" your `CLAUDE.md` and global settings.** A real mistake in runs 1 and 2 of this lab: the machine had a user-level `~\.claude\CLAUDE.md` that told every new session to read the docs of another tool and follow its workflow, and the `claude -p` sessions obeyed, wasting turns and money and skewing the measurements. The fix: `--setting-sources project` (already in `lead.py`). Check: `python -I view.py <log>` no longer shows any call outside the worktree folder.
2. **Merge conflicts.** Two sessions edit the same file (usually a shared file such as `__init__.py`, a registry list or a dependency lock file). The table says `CONFLICT: <file>` and that branch is dropped. The fix: change the prompts so each task touches only its own files; if a task does need a shared file, give the shared file to a session of its own. This lesson **did not hit** a real conflict (exercise 2).
3. **A session runs `build.py` despite being told not to.** The "self-build" column is not 0. A request is not a barrier. If it happens often: move the rule to the top of the prompt, or block it with a `PreToolUse` hook, or make sure `build.py` cannot be reached from the worktree.
4. **Orphan processes.** The script stops midway but a child `claude` or `python` keeps running. `finally` + `taskkill /T` handles most of it. A grandchild that is already an orphan needs a Job Object (exercise 4). Check with the command in section 9.
5. **Leftover worktrees.** The lead was killed hard, so it never reached `finally`. Clean up as in section 9. The next time you create worktrees you get "already exists" until you do.
6. **`UnicodeEncodeError` when printing non-ASCII text.** The Windows console uses an old code page. Put `sys.stdout.reconfigure(encoding="utf-8")` at the top of every script that might print non-ASCII text (for example text echoed from a session).
7. **`FileNotFoundError: claude`.** `claude` is not on the PATH of the Python process, or it is a `.cmd`. Set `CLAUDE` to the full path of `claude.exe`.
8. **Timeout with no commit.** Tried with `--timeout 8`: the three sessions were killed at 9 seconds, the table recorded `NO COMMIT (timeout)`, the build timed out, both fix rounds were killed, and the run ended with `final build: RED` leaving no process behind. The clean stop path works.
9. **Running in the background when you use a tool's shell.** A command longer than 2 minutes may be moved to the background. With a PowerShell window you opened yourself, just let it run and follow the log from another window.

## 11. Extension exercises

1. **A fourth, dependent task.** Add `tasks\04-report.md`: one function that uses both `number_to_words` and `is_valid`. Run it and see what that session does when the other module is not in its worktree. Lesson: how to re-split the work (hint: do it in sequence after the merge).
2. **Create a deliberate conflict.** Give two prompts the same file to edit, `lib\__init__.py` (each adds one `import` line). Run it and read the `CONFLICT` row. Then give the lead a "one session resolves the conflict" step instead of dropping the branch.
3. **A really heavy build.** Set `$env:BUILD_SECONDS = 120`, then try removing the "NEVER run build.py" line from `RULES` so every session builds on its own. Record the times and compare with the table in section 8. Change `time.sleep` into a loop that really burns CPU (for example computing primes) and measure again: is there CPU competition now?
4. **Job Object.** Write `popen_in_job` with `ctypes` (CreateJobObjectW, SetInformationJobObject with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, AssignProcessToJobObject), replacing `subprocess.Popen` in `session`. Test: tell a session to run `Start-Process` or `python -c "import time; time.sleep(999)"` in the background, kill the lead, and see whether that process dies with it.
5. **Maximum number of sessions.** Add `--parallel N`: run only N sessions at the same time (use `threading.Semaphore`). Measure with 6 tasks.
6. **A shared money cap.** Add up `total_cost_usd` across the running sessions and, when it exceeds a shared cap, `kill_tree` the remaining sessions.

## 12. Codex version: same model, `codex exec` instead of `claude -p`

The model does not depend on the tool: the lead is a script, and any session works as long as it runs non-interactively, takes its prompt on stdin and stops by itself. The Codex version is `2-parallel-sessions\codex\lead_codex.py`, and it shares `codex_common.py` at the root of this repo. The flow is identical to `lead.py`: worktrees, run in parallel, merge, build once, a fix session if red.

You need: Codex CLI logged in (`codex --version`; this lesson used 0.171.0) and Python 3.11 or newer (the script reads Codex's `config.toml` with `tomllib`).

Run it from the folder `2-parallel-sessions\codex`:

```powershell
python -I lead_codex.py --name run-1
python -I lead_codex.py --name single-1 --single-session
python -I ..\hidden-checks\hidden_check.py runs\run-1
```

The script copies `..\starter` to `runs\<name>` and creates the repo itself. The default model comes from Codex's `config.toml`, and the default reasoning effort is `medium` (use `--model` and `--effort` to change them). It passes when the table prints `final build: GREEN` and the hidden check prints `HIDDEN SCORE: 83/83`.

### How it differs from the Claude version

| | Claude version (`lead.py`) | Codex version (`lead_codex.py`) |
|---|---|---|
| Command per session | `claude -p --permission-mode acceptEdits --allowedTools ... --setting-sources project` | `codex exec -s workspace-write --ignore-user-config --json -` |
| Isolation from user config | `--setting-sources project` | `--ignore-user-config`, but on Windows you must put back `-c windows.sandbox=...` |
| Permissions | a list of allowed tools | sandbox: write inside the working folder, no network |
| Cap | `--max-budget-usd` and a timeout | timeout only: a ChatGPT plan has no money figure, the logs only have tokens |
| Measurements | `total_cost_usd` in the stream | tokens from the session log `~\.codex\sessions\...\rollout-*.jsonl` |
| Repo | plain `git init` | `git init --separate-git-dir`: the git directory lives outside the repo, with its own write permission |

Why the git directory has to be outside: Codex's `workspace-write` sandbox **does not allow writes to `.git`**, even when `.git` is added to `sandbox_workspace_write.writable_roots`. The session writes its code but `git commit` says `Unable to create '.../.git/index.lock': Permission denied`. Keeping the git directory at `runs\<name>.gitdata` and adding it to `writable_roots` lets a session inside the main repo commit.

### Measured results

One run per mode, model `gpt-6-astra`, reasoning effort `medium`, simulated 30-second build, same three tasks and same hidden check suite. The Claude numbers are from the final run in section 8.

| | Codex parallel | Codex single session | Claude parallel | Claude single session |
|---|---|---|---|---|
| Time | 147.9 s | 235.2 s | 64.5 s | 78.3 s |
| Slowest session / the session | 113.3 s (three sessions: 100-113 s) | 235.2 s (includes 1 self-build) | 31.6 s | 78.3 s |
| Cost | 57,380 weighted tokens | 38,252 weighted tokens | 0.280 USD | 0.193 USD |
| Hidden score | 83/83 | 83/83 | 83/83 | 83/83 |
| Sessions that ran `build.py` despite the ban | 0 | not applicable (allowed, ran once) | 0 | not applicable |
| Sessions that committed themselves | **no** (all three blocked by the sandbox, the lead committed for them) | yes | yes | yes |

Weighted tokens = uncached input tokens + 0.1 x cached input tokens + output tokens. Use them only to compare the two Codex modes with each other; they cannot be compared with Claude's USD.

**Reading these numbers:**
- Quality was the same in all four configurations.
- Codex was about 3 times slower than Claude per session (100-113 s against about 30 s), so the "writing code" part is much larger than the build part. That is why, with Codex, parallel was **1.59 times faster**, far clearer than Claude's 1.21 times. It agrees with the conclusion of section 8: parallel pays off when the sequential task time is large compared with the shared build.
- Parallel still costs more: 1.5 times the tokens of a single session, because each session reads the repo itself.
- One run per mode: do not treat this as an average.

### Real mistakes with the Codex version

1. **A session inside a worktree could not commit.** A worktree writes into `<name>.gitdata\worktrees\<task>\`. Even though the whole `<name>.gitdata` was in `writable_roots`, all three sessions reported `Unable to create '...\worktrees\01-ean13\index.lock': Permission denied` and stopped, with the code and tests already written. The "if a session forgot to commit, the lead commits for it" step that already existed in the Claude version saved the run: the script committed all three branches on their behalf, and the merge and build were still correct. The table prints a `lead-commit` column to show this. The single-session run (in the main repo, not a worktree) could commit.
2. **`--ignore-user-config` on Windows also drops the sandbox mode.** Without putting back `-c windows.sandbox=...`, Codex cannot run any command (see lesson 4). `codex_common.exec_command` reads this value from the machine's `config.toml` itself.
3. **A naive "self-build" count over-counts.** Counting every command that contains the text `build.py` also counts commands that only list or read the file. The script counts commands of the form `python ... build.py`.
4. **No `--max-budget-usd`.** Codex has no money cap; only the timeout (`--timeout`) remains.
