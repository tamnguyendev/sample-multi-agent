"""run.py - Claude writes, Codex reviews (or Claude reviews, as a control). The lead is this script; standard library only.

Three modes:
  benchmark  Measures the REVIEWER: the repo already holds a commit of split_bill.py with seeded bugs (seeded-bugs/ or
             seeded-bugs-hard/). The reviewer reviews that commit, the script compares the findings with
             hidden-checks/answers*.json: how many bugs were caught, how many extra findings were reported.
  flow       The real flow: Claude writes split_bill.py from the spec -> hidden score -> the reviewer reviews -> Claude
             (same session, --resume) accepts/rejects each finding and fixes -> hidden score again.
  rescore    Re-compares a finished benchmark run with the answer file (after you edit answers*.json). No AI is called.

Examples:
  python -I run.py benchmark --reviewer codex  --name bm-codex-1
  python -I run.py benchmark --reviewer claude --name bm-claude-1
  python -I run.py flow      --reviewer codex  --name flow-codex-1
  python -I run.py rescore   --name bm-codex-1 --set easy

A run lives in runs/<name>/ (the repo) and runs/<name>.lead/ (logs, result.json), outside the repo.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLAUDE = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
CODEX = shutil.which("codex") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe")
CODEX_CFG = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "config.toml"


def git(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def child_env():
    """Put this script's Python first on PATH: a session that calls `python` gets this Python, not the WindowsApps alias."""
    env = dict(os.environ)
    py = Path(sys.executable).parent
    env["PATH"] = f"{py}{os.pathsep}{py / 'Scripts'}{os.pathsep}{env.get('PATH', '')}"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_process(cmd, cwd, stdin_text, log, timeout, on_line):
    """Run a process: prompt through stdin, stdout written line by line to the log, with a timeout. Returns (seconds, timed_out)."""
    start = time.time()
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, env=child_env())
    p.stdin.write(stdin_text.encode("utf-8"))
    p.stdin.close()

    def pump():
        with open(log, "w", encoding="utf-8") as f:
            for raw in p.stdout:
                line = raw.decode("utf-8", "replace")
                f.write(line)
                f.flush()
                on_line(line)
    t = threading.Thread(target=pump, daemon=True)
    t.start()
    timed_out = False
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)  # the whole tree, by PID
        timed_out = True
    t.join(10)
    return round(time.time() - start, 1), timed_out


def claude_session(cwd, prompt, log, a, role, resume=None):
    """role = 'write' (may edit files) or 'review' (read-only). Returns a dict of measurements + the final answer text."""
    model = a.claude_model if role == "write" else a.claude_review_model
    cmd = [CLAUDE, "-p", "--model", model, "--output-format", "stream-json", "--verbose",
           "--setting-sources", "project",  # do not load the machine's user-level CLAUDE.md / settings
           "--max-budget-usd", str(a.max_usd)]
    if role == "write":
        cmd += ["--permission-mode", "acceptEdits", "--allowedTools", "Bash Read Edit Write Glob Grep"]
    else:
        # one argument per rule: a rule with a space inside, merged into one string, would be split wrongly
        cmd += ["--allowedTools", "Read", "Grep", "Glob", "Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)",
                "Bash(python -B -c:*)", "--disallowedTools", "Edit", "Write", "NotebookEdit"]
    if resume:
        cmd += ["--resume", resume]
    st = {"tool": f"claude {model}", "usd": 0.0, "tokens_in": 0, "tokens_out": 0, "commands": 0, "result": "no-result",
          "answer": "", "session_id": None}

    def on_line(line):
        try:
            ev = json.loads(line)
        except ValueError:
            return
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            st["session_id"] = ev.get("session_id")
        if ev.get("type") == "result":
            st["usd"] = ev.get("total_cost_usd", 0.0)
            st["result"] = ev.get("subtype", "?")
            st["answer"] = ev.get("result", "") or ""
            u = ev.get("usage") or {}
            st["tokens_in"] = (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                               + u.get("cache_creation_input_tokens", 0))
            st["tokens_out"] = u.get("output_tokens", 0)
        msg = ev.get("message")
        if isinstance(msg, dict) and isinstance(msg.get("content"), list):
            st["commands"] += sum(1 for b in msg["content"] if b.get("type") == "tool_use" and b.get("name") == "Bash")
    st["seconds"], timed_out = run_process(cmd, cwd, prompt, log, a.timeout, on_line)
    if timed_out:
        st["result"] = "timeout"
    return st


def codex_config():
    try:
        return tomllib.loads(CODEX_CFG.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def codex_review_session(cwd, prompt, log, a):
    """Codex reviews READ-ONLY (read-only sandbox). The user config (plugins, MCP, trusted projects) is ignored so the
    conditions match the Claude session; but on Windows the machine's sandbox mode must be kept, otherwise Codex cannot read any file."""
    cfg = codex_config()
    model = a.codex_model or cfg.get("model")
    if not model:
        sys.exit("Unknown Codex model: add --codex-model <name> (see the name in Codex: /model).")
    answer_file = log.with_suffix(".answer.md")
    cmd = [CODEX, "exec", "-s", "read-only", "--ephemeral", "--ignore-user-config", "-m", model,
           "-c", f'model_reasoning_effort="{a.codex_effort}"', "-C", str(cwd), "--json", "-o", str(answer_file)]
    sandbox = (cfg.get("windows") or {}).get("sandbox")
    if sys.platform == "win32" and sandbox:
        cmd += ["-c", f'windows.sandbox="{sandbox}"']
    cmd.append("-")  # the prompt is read from stdin
    st = {"tool": f"codex {model} ({a.codex_effort})", "usd": None, "tokens_in": 0, "tokens_out": 0, "commands": 0,
          "result": "no-result", "answer": ""}

    def on_line(line):
        try:
            ev = json.loads(line)
        except ValueError:
            return
        if ev.get("type") == "turn.completed":
            u = ev.get("usage") or {}
            st["tokens_in"] += u.get("input_tokens", 0)
            st["tokens_out"] += u.get("output_tokens", 0) + u.get("reasoning_output_tokens", 0)
            st["result"] = "success"
        if ev.get("type") == "item.completed" and (ev.get("item") or {}).get("type") == "command_execution":
            st["commands"] += 1
        if ev.get("type") in ("error", "turn.failed"):
            st["result"] = "error"
    st["seconds"], timed_out = run_process(cmd, cwd, prompt, log, a.timeout, on_line)
    if timed_out:
        st["result"] = "timeout"
    if answer_file.exists():
        st["answer"] = answer_file.read_text(encoding="utf-8", errors="replace")
    return st


def extract_json(text):
    """Take the last ```json block in the answer; if there is none, try the last [ ... ] span."""
    blocks = re.findall(r"```json\s*(.*?)```", text, re.S)
    for candidate in reversed(blocks or [text[text.find("["): text.rfind("]") + 1]]):
        try:
            v = json.loads(candidate)
            return v if isinstance(v, list) else None
        except ValueError:
            continue
    return None


def match_findings(findings, answers):
    """Each finding matches AT MOST ONE bug in the answer file: same function, preferring the bug whose lines are closest
    (within [from-1, to+1]); if none, the first bug whose keyword appears. A finding that matches no bug is 'extra'
    (a human reads it)."""
    caught, extra = {}, []
    for i, f in enumerate(findings, 1):
        text = f"{f.get('function', '')} {f.get('description', '')}".lower()
        try:
            line = int(f.get("line"))
        except (TypeError, ValueError):
            line = None
        same_fn = [b for b in answers["bugs"] if any(h in str(f.get("function", "")).lower() for h in b["functions"])] \
            or [b for b in answers["bugs"] if any(h in text for h in b["functions"])]
        near = [b for b in same_fn if line is not None and b["from"] - 1 <= line <= b["to"] + 1]
        if near:
            pick = min(near, key=lambda b: min(abs(line - b["from"]), abs(line - b["to"])))
        else:
            pick = next((b for b in same_fn if any(k.lower() in text for k in b["keywords"])), None)
        if pick:
            caught.setdefault(pick["id"], []).append(i)
        else:
            extra.append(i)
    return caught, extra


def hidden_score(repo):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "hidden-checks" / "hidden_check.py"), str(repo / "split_bill.py"), "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=child_env(), timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"passed": 0, "total": 0, "failed": [f"could not score: {r.stdout[-300:]}{r.stderr[-300:]}"]}


SETS = {"easy": ("seeded-bugs", "answers.json"), "hard": ("seeded-bugs-hard", "answers-hard.json")}


def make_repo(dest, bug_set=None):
    if dest.exists():
        sys.exit(f"{dest} already exists. Use a different --name.")
    shutil.copytree(ROOT / "starter", dest)
    git(dest, "init", "-q")
    git(dest, "add", "-A")
    git(dest, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-q", "-m", "start")
    if bug_set:  # the "writer's" commit, with seeded bugs (easy set: 6 bugs, hard set: 5 bugs)
        shutil.copy(ROOT / SETS[bug_set][0] / "split_bill.py", dest / "split_bill.py")
        git(dest, "add", "-A")
        git(dest, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-q", "-m", "Write split_bill")


def review(repo, log, a):
    prompt = (ROOT / "prompts" / "review.md").read_text(encoding="utf-8")
    if a.reviewer == "codex":
        return codex_review_session(repo, prompt, log, a)
    return claude_session(repo, prompt, log, a, "review")


def print_findings(findings):
    for i, p in enumerate(findings or [], 1):
        print(f"  {i}. [{p.get('severity', '?')}] {p.get('function', '?')} line {p.get('line', '?')}: {str(p.get('description', ''))[:150]}")


def print_matches(result):
    answers = json.loads((ROOT / "hidden-checks" / SETS[result.get("set", "easy")][1]).read_text(encoding="utf-8"))
    caught, extra = match_findings(result.get("findings") or [], answers)
    result["caught"], result["extra_findings"] = caught, extra
    print(f"\nCaught {len(caught)}/{len(answers['bugs'])} seeded bugs; {len(extra)} findings outside the answer file {extra} (read by hand).")
    for b in answers["bugs"]:
        print(f"  {b['id']} {'CAUGHT' if b['id'] in caught else 'MISSED'}  {b['description']}" + (f"  <- finding {caught[b['id']]}" if b["id"] in caught else ""))


def main():
    ap = argparse.ArgumentParser(description="Claude writes, Codex reviews (or Claude reviews, as a control).")
    ap.add_argument("mode", choices=["benchmark", "flow", "rescore"])
    ap.add_argument("--reviewer", choices=["codex", "claude"], default="codex")
    ap.add_argument("--name", required=True)
    ap.add_argument("--set", choices=["easy", "hard"], default="easy", help="benchmark: which seeded-bug set")
    ap.add_argument("--claude-model", default="sonnet", help="Claude WRITER model (flow)")
    ap.add_argument("--claude-review-model", default="sonnet", help="Claude model when Claude is the reviewer")
    ap.add_argument("--codex-model", default=None, help="default: the model in ~/.codex/config.toml")
    ap.add_argument("--codex-effort", default="medium")
    ap.add_argument("--timeout", type=int, default=900, help="time cap per session (seconds)")
    ap.add_argument("--max-usd", type=float, default=2.0, help="budget cap per Claude session (estimated USD)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    repo = ROOT / "runs" / a.name
    lead = ROOT / "runs" / (a.name + ".lead")
    if a.mode == "rescore":  # re-compare a finished benchmark run (after editing answers*.json); calls no AI
        result = json.loads((lead / "result.json").read_text(encoding="utf-8"))
        if "--set" in sys.argv:
            result["set"] = a.set
        print_matches(result)
        (lead / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    make_repo(repo, a.set if a.mode == "benchmark" else None)
    lead.mkdir(parents=True, exist_ok=True)
    result = {"mode": a.mode, "reviewer": a.reviewer, "started": time.strftime("%Y-%m-%d %H:%M"),
              "set": a.set, "writer_model": a.claude_model,
              "reviewer_model": a.claude_review_model if a.reviewer == "claude" else (a.codex_model or codex_config().get("model"))}
    t0 = time.time()

    if a.mode == "flow":
        print("1/4 Claude writes...", flush=True)
        result["write"] = claude_session(repo, (ROOT / "prompts" / "write.md").read_text(encoding="utf-8"), lead / "write.jsonl", a, "write")
        result["score_before"] = hidden_score(repo)
        print(f"    done {result['write']['seconds']}s, hidden score {result['score_before']['passed']}/{result['score_before']['total']}", flush=True)

    print(f"{'2/4' if a.mode == 'flow' else '1/1'} {a.reviewer} reviews...", flush=True)
    before = git(repo, "status", "--porcelain")[1]
    result["review"] = review(repo, lead / "review.jsonl", a)
    findings = extract_json(result["review"]["answer"])
    result["findings"] = findings
    print(f"    done {result['review']['seconds']}s, {len(findings) if findings is not None else 'UNREADABLE'} findings", flush=True)
    print_findings(findings)
    if git(repo, "status", "--porcelain")[1] != before:  # compare with the state before the review, do not blame the writer
        result["warning"] = "The reviewer dirtied the repo (edited/created files)."
        print("    WARNING:", result["warning"])

    if a.mode == "benchmark":
        print_matches(result)
    elif findings:
        print("3/4 Claude (same writer session) accepts/rejects and fixes...", flush=True)
        fix_prompt = (ROOT / "prompts" / "fix.md").read_text(encoding="utf-8") + "\n```json\n" + json.dumps(findings, ensure_ascii=False, indent=1) + "\n```\n"
        result["fix"] = claude_session(repo, fix_prompt, lead / "fix.jsonl", a, "write", resume=result["write"].get("session_id"))
        result["decisions"] = extract_json(result["fix"]["answer"])
        result["score_after"] = hidden_score(repo)
        accepted = sum(1 for q in result["decisions"] or [] if q.get("decision") == "accept")
        print(f"    done {result['fix']['seconds']}s; accepted {accepted}, rejected {len(result['decisions'] or []) - accepted}", flush=True)
        print(f"4/4 Hidden score after the fix: {result['score_after']['passed']}/{result['score_after']['total']}")
    else:
        result["score_after"] = result["score_before"]
        print("The reviewer reported nothing: skipping the fix step.")

    result["total_seconds"] = round(time.time() - t0, 1)
    for step in ("score_before", "score_after"):
        if step in result and result[step]["failed"]:
            print(f"Failed cases ({step}):", "; ".join(result[step]["failed"]))
    s = result["review"]
    print(f"\nReviewer {s['tool']}: {s['seconds']}s, {s['commands']} commands, tokens in {s['tokens_in']:,} out {s['tokens_out']:,}"
          + (f", {s['usd']:.3f} estimated USD" if s["usd"] is not None else ", (Codex on a ChatGPT plan: no USD estimate)"))
    print(f"Total {result['total_seconds']}s. Result: {lead / 'result.json'}")
    (lead / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
