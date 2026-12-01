"""Count the numbers of an Agent Teams run from Claude Code's transcripts. Standard library only.

Usage:
  python count_team.py <run-folder>                       newest lead session of that folder
  python count_team.py <run-folder> --session 1a1e0bbf    pick the lead session by session-id prefix
  python count_team.py --project-dir <transcript-folder>  point straight at the project folder in ~/.claude/projects
  add --json to print JSON; --usd-per-token 2.1e-6 to change the USD factor (default: sonnet, as in the lab)

Transcripts live in  ~/.claude/projects/<cwd, every non-alphanumeric character replaced by '-'>/ :
  <session-id>.jsonl                                  the lead's transcript
  <session-id>/subagents/agent-a<name>-<hash>.jsonl (+ .meta.json)   one transcript per teammate
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

LEAD_NAMES = {"main", "lead", "team-lead"}  # names teammates use to address the lead
CODE_SUFFIXES = {".py", ".html", ".js", ".css", ".ts"}  # the lead writing these breaks the "lead writes no code" rule


def project_dir(cwd):
    """Transcript folder for a cwd: every non-alphanumeric character becomes '-'."""
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(Path(cwd).resolve()))


def read_lines(path):
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def timestamp(e):
    t = e.get("timestamp")
    return dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() if t else None


def tool_blocks(e):
    """The tool_use blocks in one transcript line."""
    m = e.get("message") if isinstance(e.get("message"), dict) else {}
    content = m.get("content")
    if e.get("type") == "assistant" and isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "tool_use":
                yield b


def analyze(path, name, is_lead):
    """Read one transcript: tokens (for each message.id take the max of every field), messages, files written, tasks, time."""
    r = {"name": name, "turns": 0, "in": 0, "out": 0, "cw": 0, "cr": 0, "messages": [], "files_written": [],
         "tasks": 0, "start": None, "end": None}
    by_id, seen = {}, set()  # seen: tool_use block ids already counted (transcript lines can repeat)
    for e in read_lines(path):
        ts = timestamp(e)
        if ts:
            r["start"] = min(r["start"] or ts, ts)
            r["end"] = max(r["end"] or ts, ts)
        m = e.get("message") if isinstance(e.get("message"), dict) else {}
        if e.get("type") == "assistant" and m.get("id") and isinstance(m.get("usage"), dict):
            u = by_id.setdefault(m["id"], {"in": 0, "out": 0, "cw": 0, "cr": 0})
            for k, f in (("in", "input_tokens"), ("out", "output_tokens"), ("cw", "cache_creation_input_tokens"),
                         ("cr", "cache_read_input_tokens")):
                u[k] = max(u[k], m["usage"].get(f) or 0)
        for b in tool_blocks(e):
            if b.get("id") in seen:
                continue
            seen.add(b.get("id"))
            tool, args = b.get("name"), b.get("input") or {}
            if tool == "SendMessage":
                body = args.get("message")
                text = args.get("summary") or (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False))
                r["messages"].append({"at": ts, "sender": name, "to": str(args.get("to", "?")),
                                      "summary": " ".join(str(text).split())[:110]})
            elif tool in ("Write", "Edit", "NotebookEdit", "MultiEdit"):
                r["files_written"].append(str(args.get("file_path") or args.get("notebook_path") or "?"))
            elif tool in ("TaskCreate", "TaskUpdate"):
                r["tasks"] += 1
    r["turns"] = len(by_id)
    for u in by_id.values():
        for k in ("in", "out", "cw", "cr"):
            r[k] += u[k]
    r["weighted"] = r["in"] + 2 * r["cw"] + 0.1 * r["cr"] + 5 * r["out"]  # lab formula: weighted tokens
    return r


def teammate_name(path):
    """Teammate name: prefer .meta.json, otherwise take it from the file name agent-a<name>-<hash>.jsonl."""
    meta = Path(path).with_suffix(".meta.json")
    if meta.is_file():
        try:
            j = json.loads(meta.read_text(encoding="utf-8"))
            return j.get("name") or j.get("agentType") or Path(path).stem, j
        except ValueError:
            pass
    return re.sub(r"^agent-a|-[0-9a-f]{8,}$", "", Path(path).stem), {}


def pick_session(proj, prefix):
    candidates = [f for f in proj.glob("*.jsonl") if (not prefix or f.stem.startswith(prefix))]
    if not candidates:
        raise SystemExit(f"no lead transcript found in {proj}")
    return max(candidates, key=lambda f: f.stat().st_mtime)


def summarize(lead_path, usd_per_token):
    lead = analyze(lead_path, "lead", True)
    session_dir = lead_path.with_suffix("")
    mates = []
    for f in sorted((session_dir / "subagents").glob("agent-*.jsonl")):
        name, meta = teammate_name(f)
        t = analyze(f, name, False)
        t["kind"] = meta.get("taskKind", "?")
        t["model"] = meta.get("model", "?")
        mates.append(t)
    mate_names = {t["name"] for t in mates}
    everyone = [lead] + mates
    messages = sorted((x for a in everyone for x in a["messages"]), key=lambda x: x["at"] or 0)
    for x in messages:  # normalize the lead's name
        x["sender"] = "lead" if x["sender"] == "lead" or x["sender"] in LEAD_NAMES else x["sender"]
        x["to"] = "lead" if x["to"] in LEAD_NAMES else x["to"]
    counts = {"mate_to_mate": 0, "mate_to_lead": 0, "lead_to_mate": 0, "other": 0}
    for x in messages:
        if x["sender"] in mate_names and x["to"] in mate_names:
            counts["mate_to_mate"] += 1
        elif x["sender"] in mate_names and x["to"] == "lead":
            counts["mate_to_lead"] += 1
        elif x["sender"] == "lead" and x["to"] in mate_names:
            counts["lead_to_mate"] += 1
        else:
            counts["other"] += 1
    weighted = sum(a["weighted"] for a in everyone)
    start = min(a["start"] for a in everyone if a["start"])
    end = max(a["end"] for a in everyone if a["end"])
    lead_wrote_code = sorted({Path(p).name for p in lead["files_written"] if Path(p).suffix in CODE_SUFFIXES})
    return {"session": lead_path.stem, "teammates": len(mates), "seconds": round(end - start),
            "weighted_tokens": round(weighted), "usd": round(weighted * usd_per_token, 2), "messages": messages,
            "message_counts": counts, "lead_wrote_code": lead_wrote_code,
            "people": [{k: v for k, v in a.items() if k != "messages"} for a in everyone]}


def print_report(res):
    p = print
    p(f"Lead session: {res['session']}")
    p(f"Time: {res['seconds']} s ({res['seconds'] // 60} min {res['seconds'] % 60} s), from the first to the last transcript line")
    p(f"Teammates: {res['teammates']}")
    d = res["message_counts"]
    p(f"SendMessage: teammate -> teammate {d['mate_to_mate']}, teammate -> lead {d['mate_to_lead']}, "
      f"lead -> teammate {d['lead_to_mate']}, other {d['other']}")
    p(f"Weighted tokens: {res['weighted_tokens']:,} (~{res['usd']} USD with the lab factor)")
    p("")
    p(f"{'who':<12}{'turns':>6}{'in':>8}{'cache_w':>10}{'cache_r':>11}{'out':>8}{'weighted':>11}{'tasks':>6}  files written")
    for a in res["people"]:
        files = ", ".join(sorted({Path(x).name for x in a["files_written"]})) or "-"
        p(f"{a['name']:<12}{a['turns']:>6}{a['in']:>8}{a['cw']:>10}{a['cr']:>11}{a['out']:>8}{round(a['weighted']):>11}"
          f"{a['tasks']:>6}  {files}")
    p("")
    if res["lead_wrote_code"]:
        p(f"WARNING: the lead wrote code files: {', '.join(res['lead_wrote_code'])} (rule: the lead writes no code)")
    else:
        p("The lead wrote no code files (as the rules require).")
    p("")
    p("Conversation in time order (who -> who: summary):")
    if not res["messages"]:
        p("  (no messages)")
    t0 = res["messages"][0]["at"] if res["messages"] else 0
    for x in res["messages"]:
        p(f"  +{round((x['at'] or t0) - t0):>4}s  {x['sender']} -> {x['to']}: {x['summary']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", nargs="?", help="run folder (the cwd claude was started in)")
    ap.add_argument("--project-dir", help="transcript folder inside ~/.claude/projects (instead of run_dir)")
    ap.add_argument("--session", help="prefix of the lead session id")
    ap.add_argument("--usd-per-token", type=float, default=2.1e-6,
                    help="USD per weighted token (sonnet: 2.1e-6)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not (a.run_dir or a.project_dir):
        ap.error("give a run folder or --project-dir")
    proj = Path(a.project_dir) if a.project_dir else project_dir(a.run_dir)
    if not proj.is_dir():
        raise SystemExit(f"no transcripts yet: {proj}")
    res = summarize(pick_session(proj, a.session), a.usd_per_token)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print_report(res)
