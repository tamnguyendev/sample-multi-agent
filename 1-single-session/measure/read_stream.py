"""Read run.jsonl (the stream-json output of claude -p): python -I read_stream.py run.jsonl"""
import json
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")
raw = open(sys.argv[1], "rb").read()
# PowerShell's `>` writes UTF-16 (Windows PowerShell 5.1) or UTF-8 with a BOM, depending on version and settings.
text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
lines = [json.loads(l) for l in text.splitlines() if l.strip()]
start = None
final = None
agent = {}  # tool_use_id -> (subagent_type, description, seconds since start)
counts = {}
for o in lines:
    stamp = o.get("timestamp")
    if stamp and start is None:
        start = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if o["type"] == "result":
        final = o
    m = o.get("message")
    if o["type"] != "assistant" or not isinstance(m, dict):
        continue
    for c in m.get("content", []):
        if c.get("type") != "tool_use":
            continue
        who = "lead" if not o.get("parent_tool_use_id") else agent.get(o["parent_tool_use_id"], ("?",))[0]
        counts[(who, c["name"])] = counts.get((who, c["name"]), 0) + 1
        if c["name"] == "Agent":
            t = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            agent[c["id"]] = (c["input"].get("subagent_type", "?"), c["input"].get("description", ""), (t - start).total_seconds())

results = {}  # tool_use_id -> (subagent run time in ms, tokens, model)
for o in lines:
    r = o.get("tool_use_result")
    if o["type"] == "user" and isinstance(r, dict) and "totalDurationMs" in r:
        for c in o["message"]["content"]:
            if c.get("type") == "tool_result":
                results[c["tool_use_id"]] = (r["totalDurationMs"], r.get("totalTokens"), r.get("resolvedModel"))

print("== Agent calls (seconds since the start of the session) ==")
for i, (aid, (kind, desc, secs)) in enumerate(agent.items(), 1):
    ms, tok, model = results.get(aid, (0, None, "?"))
    print(f"{i:2}. +{secs:6.1f}s  {kind:9} {ms / 1000:5.1f}s {tok} tokens {model}  {desc}")
print("== Tools by who used them ==")
for (who, name), n in sorted(counts.items()):
    print(f"{who:9} {name:6} {n}")
if final:
    r = final
    print("== Result ==")
    print(f"time {r.get('duration_ms', 0) / 1000:.0f}s, {r.get('num_turns')} turns, {r.get('total_cost_usd')} USD, error: {r.get('is_error')}")
    print((r.get("result") or "")[:1500])
