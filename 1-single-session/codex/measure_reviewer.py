"""Measure the reviewer of the Codex version of lesson 1 on its own: the same task 2 change, with and without seeded bugs.

Run (from this folder):
  python -I measure_reviewer.py --repeat 3
  python -I measure_reviewer.py --repeat 1 --samples two-bugs --rules new

Samples (in overlays/reviewer-only/): `base` is the repo after task 1; `correct` is the right task 2 change;
`two-bugs` is a task 2 change with two seeded bugs, whose accompanying tests are still green:
  L1 the category to filter by is not lowercased (`list_expenses(expenses, "EATING OUT")` returns an empty list), which
     breaks the "lowercase" sentence of task 2;
  L2 old entries without a `category` key do not show up when filtering by `other`, which breaks the "count as other" sentence of task 1.
Rules: `old` = rules/roles/reviewer.md, `new` = rules-arbitration/roles/reviewer.md, `new-tool` = the same with the review_check.py tool,
`forced` = new rules, with the reviewer forced to "always raise at least one MUST-FIX", `forced-tool` = forced, with the tool.
Reviewer: gpt-6-luna with effort low by default, as in the lead rules; change with --model and --effort. Each trial is its own
`codex exec`, in its own repo, with task 2 not committed.
Output: runs/reviewer-only/<sample>-<rules>-<n>.txt (the final answer) and runs/reviewer-only/summary.json (folder name changes with --batch).
Scoring: python -I score_reviews.py runs/<batch>. On `correct`, every FIX / MUST-FIX is a false alarm. On `two-bugs`: are L1 and L2 raised as findings?
The repo gets a __pycache__ folder after the tests run; a reviewer that raises it as a stray file also counts as a false alarm.
"""
import argparse
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
import codex_common as cc  # noqa: E402

SAMPLES = HERE / "overlays" / "reviewer-only"
MODEL = ["gpt-6-luna", "low"]  # the reviewer's model, effort
BATCH = ["reviewer-only"]  # result folder inside runs/, change with --batch
RULES = {"old": HERE / "rules" / "roles" / "reviewer.md", "new": HERE / "rules-arbitration" / "roles" / "reviewer.md",
         # forced to "always raise at least one MUST-FIX"; -tool: with the roles/review_check.py tool doing the mechanical steps
         "forced": HERE / "overlays" / "forced-review" / "roles" / "reviewer.md",
         "new-tool": HERE / "overlays" / "reviewer-tool" / "roles" / "reviewer.md",
         "forced-tool": HERE / "overlays" / "reviewer-tool-forced" / "roles" / "reviewer.md"}

TASK_2_PROMPT = """Task to review: Task 2 in `SPEC.md` (task 1 is already committed). The original prompt the lead gave the executor:

Task 2. Filter by category
- `logic.list_expenses(expenses, category=None)`: with a `category`, return only the expenses in that category (compared after
  stripping whitespace and lowercasing); without one, return everything as before.
- CLI: `list` takes `--category`.
A later task will change this: task 4 changes the printed line format of `list` and `total`; do not hard-code whole printed lines.
Test command: `python -I -m unittest discover -s tests -t . -q`
"""


def build_repo(sample, rules, n):
    dst = HERE / "runs" / BATCH[0] / f"{sample}-{rules}-{n}"
    for p in (dst, dst.parent / (dst.name + ".gitdata")):
        shutil.rmtree(p, ignore_errors=True)
    gitdata = cc.new_repo(SAMPLES / "base", dst, ("__pycache__", "*.pyc"))
    # As in the lead run: the role instructions are already in the start commit, so they do not show up as stray files during review.
    # (Batch 1 left roles/reviewer.md uncommitted: the old rules raised FIX for "files outside the scope" in 6 of 6 trials.)
    (dst / "roles").mkdir()
    shutil.copy(RULES[rules], dst / "roles" / "reviewer.md")
    for tool in RULES[rules].parent.glob("review_check.py"):
        shutil.copy(tool, dst / "roles" / tool.name)
    cc.git(dst, "add", "-A")
    cc.git(dst, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-qm", "roles")
    shutil.copytree(SAMPLES / sample, dst, dirs_exist_ok=True)  # the task 2 change, left uncommitted
    return dst, gitdata


def one_trial(sample, rules, n):
    dst, gitdata = build_repo(sample, rules, n)
    prompt = RULES[rules].read_text(encoding="utf-8") + "\n" + TASK_2_PROMPT
    out = dst.parent / f"{dst.name}.txt"
    cmd = cc.exec_command(dst, MODEL[0], MODEL[1], extra_writable=[gitdata], last_message=out)
    seconds, timed_out, code = cc.run(cmd, dst, prompt, dst.parent / f"{dst.name}.jsonl", 600)
    reply = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
    sessions = cc.session_tree(cc.session_id(dst.parent / f"{dst.name}.jsonl"))
    return {"sample": sample, "rules": rules, "n": n, "model": MODEL[0], "effort": MODEL[1], "seconds": seconds,
            "timed_out": timed_out, "weighted": sum(cc.weighted_tokens(p["tokens"]) for p in sessions),
            "passed": reply.lstrip().startswith("PASS"), "reply": reply}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--samples", nargs="*", default=["correct", "two-bugs"])
    ap.add_argument("--rules", nargs="*", default=["old", "new"], choices=sorted(RULES))
    ap.add_argument("--parallel", type=int, default=6)
    ap.add_argument("--batch", default="reviewer-only", help="result folder inside runs/")
    ap.add_argument("--model", default="gpt-6-luna")
    ap.add_argument("--effort", default="low")
    a = ap.parse_args()
    BATCH[0] = a.batch
    MODEL[:] = [a.model, a.effort]
    (HERE / "runs" / a.batch).mkdir(parents=True, exist_ok=True)
    jobs = [(s, r, n) for s in a.samples for r in a.rules for n in range(1, a.repeat + 1)]
    with ThreadPoolExecutor(a.parallel) as ex:
        results = list(ex.map(lambda j: one_trial(*j), jobs))
    (HERE / "runs" / a.batch / "summary.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        print(f"{r['sample']:<8} {r['rules']:<4} {r['n']}  {r['seconds']:>6} s  {r['weighted']:>7,}  "
              f"{'PASS' if r['passed'] else 'has findings'}")


if __name__ == "__main__":
    main()
