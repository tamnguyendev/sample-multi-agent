"""Codex version of lesson 2: THE LEAD IS A SCRIPT, one `codex exec` session per task in its own git worktree.

Same flow as `../starter/lead.py`: read tasks/*.md -> one worktree + branch per task -> run in parallel -> wait for all
(with a timeout) -> merge one by one into the `integration` branch -> run build.py ONCE -> if red, one fix session -> print the table.

Run (from this folder):
  python -I lead_codex.py --name run-1                          three parallel sessions
  python -I lead_codex.py --name single-1 --single-session      baseline: one session does all three tasks and builds itself

Differences from the Claude version:
- The repo is created with `git init --separate-git-dir`: the git directory lives outside the repo (`<name>.gitdata`).
  Codex's workspace-write sandbox does not allow writes to `.git`, even when it is added to writable_roots; a git
  directory with a different name can be granted write access. Worktrees also write into this directory
  (`<name>.gitdata/worktrees/...`).
- No budget cap: Codex runs on a ChatGPT plan and its logs only contain tokens.
"""
import argparse
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
import codex_common as cc  # noqa: E402

RULES = """

=== RULES FOR THIS SESSION ===
- You do ONE task above, in the current folder (its own git worktree). Edit only the files named in the task.
- Write only the code and FAST tests for your module. Run tests with: python -m unittest tests.<test_name> (a few seconds).
- NEVER run build.py (the heavy build is run by the lead once at the end, after merging).
- Do not create subagents.
- When done, `git add -A` then `git commit` with a short message. Keep your reply short."""

RULES_SINGLE_SESSION = """

=== RULES ===
Do all three tasks above in order, in the current folder. For each task: write the code + tests, run its own fast tests.
Do not create subagents.
Finally run `python build.py` (heavy, takes tens of seconds), fix the code if it is red until it is green, then `git add -A` and `git commit`."""


def session(cwd, prompt, log, a, gitdata):
    """Run ONE codex exec session, write the JSON events to `log`, return a dict of measurements."""
    cmd = cc.exec_command(cwd, a.model, a.effort, extra_writable=[gitdata])
    seconds, timed_out, code = cc.run(cmd, cwd, prompt, log, a.timeout)
    st = {"seconds": seconds, "status": "timeout" if timed_out else ("done" if code == 0 else f"exit-{code}"),
          "self_builds": 0, "tokens": {}, "weighted": 0, "spawned": 0}
    for ev in cc.read_events(log):
        it = ev.get("item") or {}
        if ev.get("type") == "item.completed" and it.get("type") == "command_execution" and \
                re.search(r"python[^;|&]*\bbuild\.py", it.get("command", "")):
            st["self_builds"] += 1  # count times the session RAN the build (not commands that only read or list build.py)
        if ev.get("type") in ("turn.failed", "error"):
            st["status"] = "error"
    root_id = cc.session_id(log)
    if root_id:
        tree = cc.session_tree(root_id)
        for p in tree:
            for k, v in p["tokens"].items():
                st["tokens"][k] = st["tokens"].get(k, 0) + v
            st["weighted"] += cc.weighted_tokens(p["tokens"])
        st["spawned"] = len(tree) - 1
    return st


def commit_for_session(cwd, message):
    """If a session forgot to commit (or could not), the lead commits for it so the work is not lost."""
    if cc.git(cwd, "status", "--porcelain")[1]:
        cc.git(cwd, "add", "-A")
        cc.git(cwd, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-m", message)
        return True
    return False


def build(repo, a):
    started = time.time()
    try:
        r = subprocess.run([sys.executable, "build.py"], cwd=repo, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=a.timeout, env=cc.child_env())
        return r.returncode == 0, round(time.time() - started, 1), (r.stdout + r.stderr)[-3000:]
    except subprocess.TimeoutExpired:
        return False, round(time.time() - started, 1), "build timed out"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--single-session", action="store_true", help="baseline: one session does all three tasks")
    ap.add_argument("--model", help="default: the model in Codex's config.toml")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--timeout", type=int, default=900, help="timeout per session (seconds)")
    ap.add_argument("--fix-rounds", type=int, default=2)
    a = ap.parse_args()
    a.model = a.model or cc.load_config().get("model")
    if not a.model:
        sys.exit("Unknown Codex model: add --model <name>.")

    runs = HERE / "runs"
    runs.mkdir(exist_ok=True)
    repo = runs / a.name
    if repo.exists():
        sys.exit(f"{repo} already exists. Change --name.")
    gitdata = cc.new_repo(HERE.parent / "starter", repo, ("__pycache__", "*.pyc"))
    work = runs / (a.name + ".lead")  # worktrees + logs live next to the repo, outside the git tree
    (work / "log").mkdir(parents=True, exist_ok=True)
    tasks = sorted((repo / "tasks").glob("*.md"))
    t0, table, final = time.time(), [], {}
    try:
        if a.single_session:
            cc.git(repo, "checkout", "-b", "single-session")
            prompt = "\n\n".join(t.read_text(encoding="utf-8") for t in tasks)
            s = session(repo, prompt + RULES_SINGLE_SESSION, work / "log" / "single-session.jsonl", a, gitdata)
            s["lead_committed"] = commit_for_session(repo, "Single session did all three tasks")
            table.append(("single-session", s, "-"))
        else:
            items = []
            for t in tasks:
                branch, wt = f"task-{t.stem}", work / "wt" / t.stem
                code, out = cc.git(repo, "worktree", "add", "-b", branch, str(wt))
                if code:
                    sys.exit(f"worktree add failed: {out}")
                items.append((t, branch, wt))
            results = {}

            def run(t, wt):
                results[t.stem] = session(wt, t.read_text(encoding="utf-8") + RULES, work / "log" / f"{t.stem}.jsonl", a, gitdata)

            threads = [threading.Thread(target=run, args=(t, wt)) for t, _, wt in items]
            [th.start() for th in threads]
            [th.join() for th in threads]
            cc.git(repo, "checkout", "-b", "integration")
            for t, branch, wt in items:
                results[t.stem]["lead_committed"] = commit_for_session(wt, f"Lead committed task {t.stem} on its behalf")
                if cc.git(repo, "rev-list", "--count", f"integration..{branch}")[1] == "0":
                    table.append((t.stem, results[t.stem], "NO COMMIT"))
                    continue
                code, out = cc.git(repo, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid",
                                   "merge", "--no-ff", "--no-edit", branch)
                if code:
                    files = cc.git(repo, "diff", "--name-only", "--diff-filter=U")[1].replace("\n", ", ")
                    cc.git(repo, "merge", "--abort")
                    table.append((t.stem, results[t.stem], f"CONFLICT: {files or out[-120:]}"))
                else:
                    table.append((t.stem, results[t.stem], "merged"))
        green, build_secs, out = build(repo, a)
        final = {"build_seconds": build_secs, "fixes": []}
        for rnd in range(1, a.fix_rounds + 1):
            if green or a.single_session:
                break
            prompt = (f"The full build (python build.py) on the integration branch is RED. Last output:\n{out}\n\n"
                      "Fix the CODE so it goes green (do not delete or weaken tests). Re-run `python build.py` until it is green, then git commit. Keep your reply short.")
            s = session(repo, prompt, work / "log" / f"fix-{rnd}.jsonl", a, gitdata)
            commit_for_session(repo, f"Lead committed fix round {rnd} on its behalf")
            green, secs2, out = build(repo, a)
            final["fixes"].append({"round": rnd, "seconds": s["seconds"], "weighted": s["weighted"], "green": green})
            final["build_seconds"] += secs2
        final["green"] = green
        final["total_seconds"] = round(time.time() - t0, 1)
    finally:
        if not a.single_session:
            for t in tasks:
                cc.git(repo, "worktree", "remove", "--force", str(work / "wt" / t.stem))
    total = sum(s["weighted"] for _, s, _ in table) + sum(x["weighted"] for x in final.get("fixes", []))
    print(f"\n{'task':<20}{'seconds':>8}{'weighted':>10}{'self-build':>11}{'lead-commit':>12}  merge")
    for name, s, merged in table:
        print(f"{name:<20}{s['seconds']:>8}{s['weighted']:>10,}{s['self_builds']:>11}"
              f"{'yes' if s.get('lead_committed') else 'no':>12}  {merged} ({s['status']})")
    for x in final.get("fixes", []):
        print(f"{'fix round ' + str(x['round']):<20}{x['seconds']:>8}{x['weighted']:>10,}  build after fix: {'GREEN' if x['green'] else 'RED'}")
    print(f"final build: {'GREEN' if final.get('green') else 'RED'} ({final.get('build_seconds')}s)  "
          f"total time: {final.get('total_seconds')}s  total weighted tokens: {total:,}")
    (work / "result.json").write_text(json.dumps({"model": a.model, "effort": a.effort, "table": table, "final": final,
                                                  "total_weighted": total}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
