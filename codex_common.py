"""Shared helpers for the Codex versions of lessons 1 and 2: run `codex exec`, read Codex session logs to count tokens.

Standard library only. Tested with Codex CLI 0.171.0 on Windows 11.
"""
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

CODEX_HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
CODEX = shutil.which("codex") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe")


def load_config():
    try:
        return tomllib.loads((CODEX_HOME / "config.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def git(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def child_env():
    """Put this script's Python first on PATH, so a session that calls `python` gets this Python, not the WindowsApps alias."""
    env = dict(os.environ)
    py = Path(sys.executable).parent
    env["PATH"] = f"{py}{os.pathsep}{py / 'Scripts'}{os.pathsep}{env.get('PATH', '')}"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def new_repo(src, dst, ignore, external_git=True):
    """Copy `src` to `dst` (skipping the names in `ignore`), git init, make the first commit.

    external_git=True: the git directory lives OUTSIDE the repo (`<dst>.gitdata`). Reason: Codex's workspace-write
    sandbox does not allow writes to `.git` inside the working directory, even when it is added to writable_roots;
    moving the git directory out and granting write access to it separately lets the lead commit while the sandbox
    stays on."""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*ignore))
    gitdata = dst.parent / (dst.name + ".gitdata")
    if external_git:
        git(dst, "init", "-q", f"--separate-git-dir={gitdata}")
    else:
        git(dst, "init", "-q")
    git(dst, "add", "-A")
    git(dst, "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-qm", "start")
    return gitdata


def exec_command(cwd, model, effort, sandbox="workspace-write", extra_writable=(), json_out=True, last_message=None):
    """Build a `codex exec` command line. Ignores the user config (plugins, MCP, global AGENTS.md) so the session only
    sees the project; but on Windows the machine's sandbox mode must be kept, or Codex cannot run any command.
    No --ephemeral: subagents need the parent's session log, without it spawn_agent fails."""
    cmd = [CODEX, "exec", "-s", sandbox, "--ignore-user-config", "-m", model,
           "-c", f'model_reasoning_effort="{effort}"', "-C", str(cwd)]
    sb = (load_config().get("windows") or {}).get("sandbox")
    if sys.platform == "win32" and sb:
        cmd += ["-c", f'windows.sandbox="{sb}"']
    if extra_writable:
        cmd += ["-c", f"sandbox_workspace_write.writable_roots={json.dumps([str(p) for p in extra_writable])}"]
    if json_out:
        cmd.append("--json")
    if last_message:
        cmd += ["-o", str(last_message)]
    cmd.append("-")  # the prompt is read from stdin
    return cmd


def run(cmd, cwd, prompt, log, timeout):
    """Run one process with the prompt on stdin, write stdout to `log` line by line, kill the whole process tree on
    timeout. Returns (seconds, timed_out, exit_code)."""
    start = time.time()
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=child_env())
    p.stdin.write(prompt.encode("utf-8"))
    p.stdin.close()

    def pump():
        with open(log, "wb") as f:
            for line in p.stdout:
                f.write(line)
                f.flush()

    th = threading.Thread(target=pump, daemon=True)
    th.start()
    timed_out = False
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            p.kill()
        p.wait()
    th.join(timeout=10)
    return round(time.time() - start, 1), timed_out, p.returncode


def read_events(log):
    """The JSON events of `codex exec --json`."""
    for line in Path(log).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def session_id(log):
    for ev in read_events(log):
        if ev.get("type") == "thread.started":
            return ev.get("thread_id")
    return None


def _rollouts_by_id():
    """{session id: log file} for every Codex session of the last 2 days (enough for one run)."""
    out = {}
    root = CODEX_HOME / "sessions"
    cutoff = time.time() - 2 * 86400
    for f in root.rglob("rollout-*.jsonl"):
        if f.stat().st_mtime < cutoff:
            continue
        out[f.stem[-36:]] = f
    return out


def _read_rollout(f):
    meta, parent, tokens, calls, edited = None, None, {}, [], []
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        p = e.get("payload") or {}
        if e.get("type") == "session_meta" and meta is None:
            meta = p
            src = p.get("source")
            if isinstance(src, dict):
                parent = ((src.get("subagent") or {}).get("thread_spawn") or {}).get("parent_thread_id")
        if p.get("type") == "token_count" and (p.get("info") or {}).get("total_token_usage"):
            tokens = p["info"]["total_token_usage"]
        if p.get("type") == "function_call" and p.get("name") in ("spawn_agent", "followup_task"):
            try:
                a = json.loads(p.get("arguments") or "{}")
            except ValueError:
                a = {}
            calls.append({"tool": p["name"], "task_name": a.get("task_name") or a.get("target"),
                          "model": a.get("model"), "effort": a.get("reasoning_effort"), "fork": a.get("fork_turns"),
                          "at": e.get("timestamp")})
        if p.get("type") == "custom_tool_call":
            # Codex 0.171 runs tools through "code mode": one `exec` call holds JS code that calls tools.apply_patch(...),
            # so look for patch headers anywhere in the input string, not only in calls named apply_patch.
            edited += [m.group(2).replace("\\\\", "/").strip() for m in
                       re.finditer(r"\*\*\* (Add|Update|Delete) File: (.+?)(?:\\n|\n|\"|$)", str(p.get("input") or ""))]
    return {"meta": meta, "parent": parent, "tokens": tokens, "calls": calls, "edited_files": edited, "file": str(f)}


def session_tree(root_id):
    """The root session and all its descendant sessions (subagents); per session: tokens, spawn calls, files edited
    with apply_patch."""
    every = {sid: _read_rollout(f) for sid, f in _rollouts_by_id().items()}
    out, queue = [], [root_id]
    while queue:
        sid = queue.pop(0)
        if sid not in every:
            continue
        r = every[sid]
        src = (r["meta"] or {}).get("source")
        ts = ((src or {}).get("subagent") or {}).get("thread_spawn") if isinstance(src, dict) else None
        r["id"] = sid
        r["name"] = "lead" if sid == root_id else ((ts or {}).get("agent_path") or "?").rsplit("/", 1)[-1]
        r["model"] = None
        out.append(r)
        queue += [c for c, x in every.items() if x["parent"] == sid]
    return out


def weighted_tokens(t):
    """Uncached input tokens + 0.1 x cached input tokens + output tokens (including reasoning). Only for relative
    comparison; Codex runs on a ChatGPT plan, so there is no dollar figure."""
    inp = t.get("input_tokens", 0)
    cached = t.get("cached_input_tokens", 0)
    out = t.get("output_tokens", 0)
    return round(inp - cached + 0.1 * cached + out)
