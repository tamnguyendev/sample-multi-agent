"""Codex version of lesson 1: one `codex exec` session acts as the lead and hands tasks to subagents with spawn_agent.

Run (from this folder):
  python -I run_codex.py --name run-1
  python -I run_codex.py --name run-2 --model gpt-6-astra --effort medium --timeout 1800

What it does: copy `../starter` (without CLAUDE.md and .claude) plus `rules/` into `runs/<name>`, run git init (the git directory is kept
outside the repo, see codex_common.new_repo), run the lead, then measure: time, tokens per session, number of spawns, number of commits,
number of tests, and the hidden check suite `../hidden-checks/run_hidden.py`. The result is written to `runs/<name>.result.json`.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
import codex_common as cc  # noqa: E402

LEAD_PROMPT = "Read AGENTS.md and SPEC.md, then do every task in SPEC.md following the lead rules in AGENTS.md."


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--model", help="the lead's model (default: the model in Codex's config.toml)")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--timeout", type=int, default=1800, help="time cap, in seconds")
    ap.add_argument("--clean", action="store_true", help="delete an earlier run with the same name")
    ap.add_argument("--rules", default="rules", help="folder of rules + roles copied into the repo (rules, or rules-arbitration)")
    ap.add_argument("--overlay", nargs="*", default=[],
                    help="overlays in overlays/ copied over after --rules: filter-bug (a filter function that is wrong on purpose), "
                         "forced-review (the reviewer is forced to raise findings), weak-executor (cheap executor model), "
                         "reviewer-tool, reviewer-tool-forced")
    a = ap.parse_args()

    model = a.model or cc.load_config().get("model")
    if not model:
        sys.exit("Cannot tell the Codex model: add --model <name>.")
    runs = HERE / "runs"
    runs.mkdir(exist_ok=True)
    dst = runs / a.name
    gitdata = runs / (a.name + ".gitdata")
    if dst.exists() or gitdata.exists():
        if not a.clean:
            sys.exit(f"{dst} already exists. Change --name or add --clean.")
        shutil.rmtree(dst, ignore_errors=True)
        shutil.rmtree(gitdata, ignore_errors=True)

    # Start: the code and spec of lesson 1, minus Claude's own files, plus the lead rules and the role instructions for Codex.
    shutil.copytree(HERE.parent / "starter", dst,
                    ignore=shutil.ignore_patterns("CLAUDE.md", ".claude", "__pycache__", "*.pyc"))
    shutil.copytree(HERE / a.rules, dst, dirs_exist_ok=True)
    for overlay in a.overlay:
        shutil.copytree(HERE / "overlays" / overlay, dst, dirs_exist_ok=True)
    cc.git(dst, "init", "-q", f"--separate-git-dir={gitdata}")
    cc.git(dst, "add", "-A")
    cc.git(dst, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-qm", "start")

    log = runs / (a.name + ".jsonl")
    cmd = cc.exec_command(dst, model, a.effort, extra_writable=[gitdata])
    print(f"Running the Codex lead ({model}, {a.effort}) in {dst} ...", flush=True)
    seconds, timed_out, code = cc.run(cmd, dst, LEAD_PROMPT, log, a.timeout)
    print(f"Finished after {seconds} s, exit code {code}{', TIMED OUT' if timed_out else ''}.")

    # Measure.
    root_id = cc.session_id(log)
    sessions = cc.session_tree(root_id) if root_id else []
    final_answer = ""
    for ev in cc.read_events(log):
        it = ev.get("item") or {}
        if ev.get("type") == "item.completed" and it.get("type") == "agent_message":
            final_answer = it.get("text", "")
    _, history = cc.git(dst, "log", "--format=%s")
    commits = [line for line in history.splitlines() if line and line != "start"]
    _, first = cc.git(dst, "rev-list", "--max-parents=0", "HEAD")
    test = subprocess.run([sys.executable, "-I", "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"],
                          cwd=dst, capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Ran (\d+) test", test.stderr)
    hidden = subprocess.run([sys.executable, "-I", str(HERE.parent / "hidden-checks" / "run_hidden.py"), str(dst)],
                            env=cc.child_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    m_hidden = re.search(r"TOTAL: (\d+)/(\d+)", hidden.stdout)
    # Old tests may only be added to, never removed: count the deleted lines in the two pre-existing test files.
    _, removed = cc.git(dst, "diff", "--numstat", first.strip(), "--", "tests/test_cli.py", "tests/test_logic.py")
    changed_old_tests = {d.split("\t")[2]: int(d.split("\t")[1]) for d in removed.splitlines() if d.count("\t") == 2}

    result = {
        "name": a.name, "rules": a.rules, "lead_model": model, "effort": a.effort, "seconds": seconds, "timed_out": timed_out,
        "exit_code": code, "commits": commits, "test_count": int(m.group(1)) if m else None, "tests_green": test.returncode == 0,
        "hidden_score": f"{m_hidden.group(1)}/{m_hidden.group(2)}" if m_hidden else hidden.stdout[-300:],
        "changed_old_tests": changed_old_tests,
        "sessions": [{"name": p["name"], "tokens": p["tokens"], "weighted": cc.weighted_tokens(p["tokens"]),
                      "spawns": p["calls"], "edited_files": p["edited_files"]} for p in sessions],
        "final_answer": final_answer,
        "overlays": a.overlay,
        "arbitration_log": (dst / "ARBITRATION-LOG.md").read_text(encoding="utf-8", errors="replace")
        if (dst / "ARBITRATION-LOG.md").exists() else None,
    }
    result["total_weighted"] = sum(p["weighted"] for p in result["sessions"])
    result["lead_edited_code"] = [t for t in (sessions[0]["edited_files"] if sessions else [])
                                  if t.replace("\\", "/").split("/")[0] in ("expense_book", "tests")
                                  or "/expense_book/" in t.replace("\\", "/") or "/tests/" in t.replace("\\", "/")]
    (runs / (a.name + ".result.json")).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Commits after start: {len(commits)}")
    for c in reversed(commits):
        print("  ", c)
    print(f"Tests in the repo: {result['test_count']} ({'green' if result['tests_green'] else 'RED'})")
    print(f"Hidden check suite: {result['hidden_score']}")
    print(f"Lead edited code itself: {result['lead_edited_code'] or 'no'}")
    print("Sessions:")
    for p in result["sessions"]:
        t = p["tokens"]
        print(f"  {p['name']:<14} in {t.get('input_tokens', 0):>9,}  cached {t.get('cached_input_tokens', 0):>9,}  "
              f"out {t.get('output_tokens', 0):>7,}  weighted {p['weighted']:>8,}  spawns {len(p['spawns'])}")
    print(f"Total weighted tokens: {result['total_weighted']:,}")
    print("Lead's final answer:\n" + final_answer)


if __name__ == "__main__":
    main()
