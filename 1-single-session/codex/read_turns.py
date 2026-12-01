"""Print every reply of each subagent (executor, reviewer) from one run of run_codex.py.

Usage (from this folder):  python -I read_turns.py runs/<name>.jsonl [max characters per turn, default 1500]

Each subagent is printed in spawn order; a reviewer that was sent back (followup_task) has several turns. Read it next to the
run's ARBITRATION-LOG.md to compare the reviewer's findings with the lead's decisions.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
import codex_common as cc  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) >= 2 else 2)
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
    for p in cc.session_tree(cc.session_id(Path(sys.argv[1]))):
        if p["name"] == "lead":
            continue
        turns = []
        for line in Path(p["file"]).read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            payload = ev.get("payload") or {}
            if ev.get("type") == "event_msg" and payload.get("type") == "task_complete":
                turns.append(payload.get("last_agent_message") or "")
        for i, text in enumerate(turns, 1):
            print(f"===== {p['name']} turn {i}  (weighted tokens for the whole session {cc.weighted_tokens(p['tokens']):,})")
            print(text[:limit])
            print()


if __name__ == "__main__":
    main()
