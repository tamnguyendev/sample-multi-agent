# Lesson 4 (hybrid). Claude writes, Codex reviews

**You will learn**
- Why a reviewer from a **different tool** catches things the writer's own model misses.
- How a small Python script (`run.py`) drives two tools: `claude -p` writes and fixes, `codex exec` reviews read-only.
- How to measure a reviewer on code with **seeded bugs** (bugs planted on purpose), and how to read the result table.
- How to run the real write, review, fix flow and read its four steps.
- Why "0 findings outside the answer file" must be checked **by hand**.

**Before you start**
- Tools: Windows, PowerShell, git, Python 3.11 or newer (the script uses `tomllib`), Claude Code signed in, Codex CLI signed in.
  Install and check them with [START-HERE.md](START-HERE.md#2-install-and-check-the-tools). Every script uses the standard library only.
- Read [START-HERE.md](START-HERE.md#1-words-you-will-meet) if *reviewer*, *seeded bug*, *sandbox* or *hidden check suite* are new words.
- Lessons 1.2 and 2.2 (Codex) are helpful but not required. Lesson 5 continues with measuring reviewers more carefully.

**Time:** about 30 minutes. One `benchmark` run takes 40 seconds to 2 minutes; one `flow` run takes 1 to 6 minutes
(Codex reviews were slow when many agent sessions ran on the same machine).

**Cost:** measured on the English version (Dec 1 2026): `benchmark` with the Claude reviewer 0.203 estimated USD; `flow` with the Claude writer
0.148 estimated USD plus a Codex review. Codex on a ChatGPT plan reports tokens only (no USD). "Estimated USD" is an API-price equivalent; on a
subscription you are not billed that amount. Original Vietnamese version, Nov 30 2026: Claude reviews 0.11 to 0.21 USD.

> **Numbers note.** Section 7 puts two sets of numbers side by side. The **English version** numbers were measured on Dec 1 2026
> (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0, several agent sessions running on the machine at once, so wall-clock times are somewhat inflated).
> The **original Vietnamese version** numbers were measured Nov 30 - Dec 1 2026 and were not re-run; prompts and identifiers quoted from those runs are translated.
> Each configuration ran once (English) or twice (original), so all numbers are illustrations.

---

## 1. What this model is, and when to use it

The reason to want a reviewer from a **different tool**: a reviewer with the same model and the same way of thinking as the writer
tends to miss exactly what the writer missed. A different model, reading with a clean context, has different blind spots.

```text
           run.py  (a script, not an AI)
              |
   1. claude -p  WRITES split_bill.py from SPEC.md, tests it, commits
              |                                   -> hidden score #1
   2. codex exec -s read-only  REVIEWS the last commit, returns JSON findings
              |
   3. claude -p --resume (same writer session)  ACCEPTS/REJECTS each finding, fixes, commits
              |                                   -> hidden score #2
           result table
```

The lesson has two modes (plus a free re-scoring mode):

- **`benchmark`**: measures the reviewer on its own. The repo already holds a commit of `split_bill.py` with seeded bugs (the easy
  set has 6 bugs, the hard set 5). The reviewer reviews that commit and the script compares its findings with an answer file:
  how many bugs were caught, how many extra items were reported.
- **`flow`**: the real flow in the diagram above.
- **`rescore`**: re-compares a finished `benchmark` run with the answer file, with no AI call.

**Use it when:**
- The change is risky (money, permissions, data) and the spec has details that are easy to misread.
- You want a cheap review step (about 1 minute) before merging, with no human needed.

**Do not use it when:**
- The task is small, the spec is clear and a good test suite already exists. The measurements in section 7 show that in that case the
  writer gets it right the first time, the reviewer only reports minor things, and the extra fix step adds code that is not needed.

## 2. Concepts for the Codex side

If you know Claude Code but not Codex, this table maps the parts used here.

| Idea | Claude Code side | Codex side |
|---|---|---|
| Headless run (no interactive screen, stops when done) | `claude -p "..."` | `codex exec ...` |
| Limit what the reviewer may do | `--allowedTools` and `--disallowedTools` (a list of allowed tools) | `-s read-only`: an OS **sandbox** that blocks every write. Codex can still run `git diff` or `python -B -c` to test a hypothesis |
| Rules file the agent reads at start | `CLAUDE.md` | `AGENTS.md` (in `starter\` both files exist with the same rules) |
| Ignore your own machine's settings | `--setting-sources project` | `--ignore-user-config` (skips plugins, MCP servers and the trusted-project list in `~/.codex/config.toml`) |
| Default model | `--model` | `-m`, default read from `~/.codex/config.toml` |
| Cost report | `total_cost_usd` (estimated USD) | tokens only on a ChatGPT plan; no USD |
| Where `run.py` keeps the logs | `runs\<name>.lead\write.jsonl`, `review.jsonl`, `fix.jsonl` | `runs\<name>.lead\review.jsonl` (events) and `review.answer.md` (the final answer) |

Both tools' work in a run ends up in two places: the repo the agents worked in (`runs\<name>\`) and the logs and `result.json`
(`runs\<name>.lead\`), kept **outside** the repo so the reviewer never sees them.

## 3. The files of the lesson

```text
4-claude-writes-codex-reviews\
  run.py                  lead: orchestrates write / review / fix, scores, prints the table
  starter\                starting repo: SPEC.md (the spec), split_bill.py (empty stub), AGENTS.md, CLAUDE.md
  prompts\                task prompts: write.md, review.md (shared by Codex and Claude), fix.md
  seeded-bugs\split_bill.py       version with 6 obvious bugs seeded
  seeded-bugs-hard\split_bill.py  version with 5 detailed bugs (the code looks careful, the docstrings state the spec correctly)
  hidden-checks\          hidden check with 35 cases, answer files, the correct version (the writer and the reviewer never see them)
  runs\                   created by run.py; not published
```

The task: a module that splits a group bill in VND (Vietnamese dong, a currency with no cents). It has an even split with a remainder,
a weighted split by largest fractional part, a service fee rounded half up, and it must not modify the caller's data. The spec is small
but has many places to go wrong.

## 4. Step by step

### Step 1. Check the tools

```powershell
where.exe claude
codex --version
codex login status
python --version
```

**Expected output:** the path of `claude`, the Codex CLI version number, a "Logged in" line, and `Python 3.11.x` or newer.
If `codex` is not on PATH, the script looks for `%LOCALAPPDATA%\Programs\OpenAI\Codex\bin\codex.exe`. If `claude` is not on PATH it looks in
`%USERPROFILE%\.local\bin\claude.exe`. If `python` opens the Microsoft Store, use the full path to a real `python.exe` everywhere this lesson writes `python`.

### Step 2. Check the hidden check (free, no AI)

```powershell
cd <repo>\4-claude-writes-codex-reviews
python -I hidden-checks\hidden_check.py hidden-checks\split_bill_reference.py
python -I hidden-checks\hidden_check.py seeded-bugs-hard\split_bill.py
```

**Expected output:** `Passed 35/35` for the correct version, and `Passed 27/35` (followed by `FAILED: ...` lines) for the hard-bug version.
Two more reference points, checked on this repo: the easy-bug version scores `Passed 24/35`; the empty starter stub scores `Passed 0/35`, failing cleanly with no crash.

### Step 3. Measure the reviewer on the hard bug set

Each command makes a fresh run. `--name` must not repeat: a name that already exists stops with `... already exists. Use a different --name.`

```powershell
python -I run.py benchmark --set hard --reviewer claude --name hard-claude-1
python -I run.py benchmark --set hard --reviewer codex  --name hard-codex-1
```

Flags: `--set easy|hard` (default `easy`), `--reviewer codex|claude` (default `codex`), `--name` (required).

**Expected output.** The real output of the English run with the Claude reviewer (Dec 1 2026; long finding lines are cut by `run.py` itself):

```text
1/1 claude reviews...
    done 36.7s, 6 findings
  1. [high] service_fee line 38: The rounding offset is 49_999 instead of 50_000, so an exact half rounds down. The spec says 500 VND rounds up. service_fee(50000, 5) has a raw fee of
  2. [high] split_by_weight line 28: sorted(..., reverse=True) on (fraction, index) also reverses the tie order, so equal fractional parts favour the later entry. The spec says whoever co
  3. [high] bill line 56: The service fee is computed and rounded per item and then summed. The spec says to call service_fee once on the total of all item amounts. With two it
  4. [medium] bill line 53: eaters is rebuilt in the order of people. The spec says to split in the order of eaters, so the remainder goes to the wrong person: price 11, eaters [
  5. [medium] bill line 48: The quantity check is qty < 0, but the spec requires qty >= 1 and a ValueError otherwise. An item with price 10000 and qty 0 is accepted and returns {
  6. [low] bill line 48: Item keys are read without validation, so a malformed item lets KeyError escape. The spec says every input error raises ValueError and KeyError must n

Caught 5/5 seeded bugs; 0 findings outside the answer file [] (read by hand).
  K1 CAUGHT  reverse=True also reverses the secondary key: on equal fractional parts the person LATER in the dict goes first  <- finding [2]
  K2 CAUGHT  +49_999 instead of +50_000: exactly half (500 VND) is rounded down  <- finding [1]
  K3 CAUGHT  qty < 0 instead of qty < 1: a quantity of 0 is accepted  <- finding [5, 6]
  K4 CAUGHT  Re-sorts the eaters into the order of people: the remainder no longer follows the order in eaters  <- finding [4]
  K5 CAUGHT  Fee is computed and rounded per item and then summed, instead of on the total of the item amounts  <- finding [3]

Reviewer claude sonnet: 36.7s, 2 commands, tokens in 117,810 out 2,821, 0.203 estimated USD
```

With the Codex reviewer (`gpt-6-astra`, effort medium) the same run printed `done 112.1s, 7 findings`, `Caught 5/5 seeded bugs`, and
`Reviewer codex gpt-6-astra (medium): 112.1s, 5 commands, tokens in 55,687 out 1,661`. The finding text is the reviewer's own
wording, so yours will differ; the `Caught x/5` line and the K1-K5 rows are what you compare.

> **Check the extras by hand.** The line `0 findings outside the answer file` was printed in **both** English runs, yet findings 6 and 7 of the Codex run
> and finding 6 of the Claude run are not seeded bugs. The scoring rule is: a finding matches a bug when it names the same function and its line is within
> one line of the bug's lines. These extra findings were in the same function (`bill`), so the script counted them under `K3` (a bug about quantity checks)
> even though they describe other problems. Always open `runs\<name>.lead\result.json` or the printed findings and read every finding yourself.
> Section 7 shows what they were.

If a new run prints `WARNING: The reviewer dirtied the repo`, the reviewer edited or created a file; see Troubleshooting.

### Step 4. Run the real flow

```powershell
python -I run.py flow --reviewer codex  --name flow-codex-1
python -I run.py flow --reviewer claude --name flow-claude-1
```

Four steps run in order: Claude writes `split_bill.py` and its own tests from `SPEC.md` and commits, the hidden check scores it, the reviewer reviews the
last commit, and (only if the reviewer reported something) the same Claude session accepts or rejects each finding, fixes and commits, and is scored again.

**Expected output**, copied from the real English run with `--reviewer codex` (Dec 1 2026):

```text
1/4 Claude writes...
    done 52.3s, hidden score 35/35
2/4 codex reviews...
    done 339.4s, 0 findings
The reviewer reported nothing: skipping the fix step.

Reviewer codex gpt-6-astra (medium): 339.4s, 2 commands, tokens in 61,377 out 220, (Codex on a ChatGPT plan: no USD estimate)
Total 392.3s.
```

The final line also prints `Result: <path to result.json>`. Here the writer was right the first time (35/35), so the reviewer had nothing to report and
step 3/4 was skipped. The writer cost 0.148 estimated USD and wrote 21 tests of its own. When the reviewer **does** report findings you see two more lines:
`3/4 Claude (same writer session) accepts/rejects and fixes...`, then `    done <s>s; accepted N, rejected M`, then `4/4 Hidden score after the fix: P/35`.

The Codex review took 339 s only because about five other agent sessions ran on the machine at the same time. The original Vietnamese runs took 71 to 97 s.

### Step 5. Tune and re-score (optional)

Useful parameters: `--claude-model haiku` (the writer's model; default `sonnet`), `--claude-review-model sonnet`, `--codex-model <name>` (default: taken from
`~/.codex/config.toml`), `--codex-effort medium`, `--timeout 900` (seconds cap per session), `--max-usd 2.0` (budget cap per Claude session).

If you edit the matching rules in `hidden-checks\answers*.json`, re-score a finished `benchmark` run without any AI call:

```powershell
python -I run.py rescore --name hard-codex-1 --set hard
```

**Expected output:** the `Caught x/5 seeded bugs ...` block again, from the saved findings.

The keyword lists in the answer files were tuned on reviewer reports written in Vietnamese, in the original version of this lab. The English runs above
matched by the line-number rule. Treat keyword-only matches in English as unverified.

### Step 6. Where the logs are

Everything a run leaves is in `runs\<name>.lead\`, outside the repo: `write.jsonl`, `review.jsonl`, `review.answer.md` (Codex), `fix.jsonl` and
`result.json` (findings, decisions, scores, tokens). The repo the agents worked in is `runs\<name>\`; `git log` there shows the writer's commit and the fix commit.
Delete a run by removing both folders.

## 5. The important parts of `run.py`

**Codex reviews read-only, isolated from the machine's configuration:**

```text
codex exec -s read-only --ephemeral --ignore-user-config -m <model> -c model_reasoning_effort="medium"
           -c windows.sandbox="<value from config.toml>" -C <repo> --json -o <answer.md> -
```

- `-s read-only`: the sandbox blocks writes. Codex can still run `git diff` and `python -B -c` to test a hypothesis.
- `--ephemeral`: no session is saved to Codex's history.
- `--ignore-user-config`: does not load the plugins, MCP servers and trusted-project list from your configuration. This matches
  `--setting-sources project` on the Claude side.
- On Windows you must put `windows.sandbox` back, because `--ignore-user-config` drops that line too (see Troubleshooting).
- The trailing `-`: the prompt is read from stdin. The script writes the prompt to stdin and closes it.
- `--json`: JSONL events; the script counts commands and tokens from `turn.completed`. `-o` writes the final answer to a file.

**Claude reviews read-only:** `--allowedTools Read Grep Glob "Bash(git diff:*)" "Bash(git log:*)" "Bash(git show:*)" "Bash(python -B -c:*)"`
together with `--disallowedTools Edit Write NotebookEdit`. One argument per rule.

**The same review prompt** (`prompts\review.md`) for both sides. The answer ends with one JSON block holding `file`, `line`,
`function`, `description`, `severity`, so the script can read and compare it.

**Fixing in the same session that wrote the code** (`claude -p --resume <session_id>`): the writer remembers why it wrote the code
that way, so it decides for itself whether to accept or reject each finding.

## 6. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `... already exists. Use a different --name.` | the run name was used before | pick a new `--name`, or delete `runs\<name>` and `runs\<name>.lead` |
| `Unknown Codex model: add --codex-model <name>` | no `model` in `~/.codex/config.toml` | pass `--codex-model <name>` (see the name in Codex with `/model`) |
| Codex returns "blocked by policy", cannot read any file, then reports "cannot determine" | `--ignore-user-config` on Windows also drops the sandbox mode | put back `-c windows.sandbox="<old value>"`; `run.py` reads this value from `config.toml` itself |
| Codex hangs with "Reading additional input from stdin..." when run from a script | the prompt was not given | pass the prompt through stdin with the argument `-`, then close stdin (`run.py` does) |
| The review is slow and expensive | the machine's default Codex effort is `xhigh` | set it explicitly: `--codex-effort medium` (the default in `run.py`) |
| The script says `WARNING: The reviewer dirtied the repo` | the writer's `__pycache__` or a reviewer-created file shows up in `git status` | the starter has a `.gitignore`; the script compares git state before and after the review; read the diff if it still appears |
| The line `done <s>s, UNREADABLE findings` | the answer had no valid JSON block | open `runs\<name>.lead\review.answer.md` (Codex) or `review.jsonl` (Claude) and check the last block; rerun with a new name |
| A rule like `Bash(git diff:*)` is split wrongly | `--allowedTools` merged into one string | one argument per rule (`run.py` does) |
| `json.loads` fails with "Unexpected UTF-8 BOM" | PowerShell 5.1 `Set-Content -Encoding utf8` writes a BOM | write files with Python or an editor, not `Set-Content` |
| One finding counted for two bugs, or extras counted under a bug | the matching rule is a heuristic | each finding matches at most one bug, preferring the nearest line (within 1); a human still reads every finding (Step 3) |
| Session ends with `timeout` | a session ran longer than `--timeout` (default 900 s) | raise `--timeout`; check whether other agent sessions are slowing the machine |
| The Microsoft Store opens when a session calls `python` | `python` is the WindowsApps alias | run `run.py` with a real `python.exe` path; the script puts that Python first on PATH for its child sessions |

## 7. Numbers

Two sets of numbers, labeled. The **English version** column is Dec 1 2026 (one run per configuration). The **original Vietnamese version** is Nov 30 - Dec 1 2026
(Claude Code 2.1.332, Codex CLI 0.171.0, gpt-6-astra, effort medium, each configuration run twice, not re-run on English). The Claude reviewer is sonnet.
Codex on a ChatGPT plan has no USD estimate.

**Measuring the reviewer (`benchmark`), hard set (5 seeded bugs):**

| Reviewer | Version | Caught | Findings | Time | Tokens in / out | Estimated USD |
|---|---|---|---|---|---|---|
| Claude | English, Dec 1 2026 | 5/5 | 6 | 36.7 s | 117,810 / 2,821 | 0.203 |
| Claude | original Vietnamese | 5/5, 5/5 | 2 extra items | 34, 38 s | 120-166 thousand / 3.4-3.5 thousand | 0.11; 0.12 |
| Codex | English, Dec 1 2026 | 5/5 | 7 | 112.1 s | 55,687 / 1,661 | - |
| Codex | original Vietnamese | 5/5, 5/5 | 3 extra items | 87, 71 s | 62-82 thousand / 1.7-2.2 thousand | - |

**Measuring the reviewer, easy set (6 seeded bugs), original Vietnamese version only (not re-run on English):**

| Reviewer | Caught | Time | Commands | Tokens in / out | USD | Extra items |
|---|---|---|---|---|---|---|
| Codex | 6/6, 6/6 | 78, 97 s | 3-4 | 80-82 thousand / 1.8-1.9 thousand | - | 1-2: number types, item missing a key |
| Claude | 6/6, 6/6 | 43, 36 s | 2 | 121 thousand / 2.9 thousand | 0.21; 0.11 | 1: item missing a key |

**What the extra findings were (English version, hard set):**

| Finding | Reviewer | What it says | Seeded bug? | How the script scored it |
|---|---|---|---|---|
| 6 | Claude | a malformed item (a missing key) lets a raw `KeyError` escape instead of a `ValueError` | no | counted under K3 by the line rule |
| 6 | Codex | `fee_percent` is only validated inside the item loop: `bill([], 21, ['Ann'])` returns `{'Ann': 0}` instead of raising | no (a real bug the author did not plant) | counted under K3 by the line rule |
| 7 | Codex | no type validation | no | counted under K3 by the line rule |

So `Caught 5/5` is right, but `0 findings outside the answer file` is wrong in both English runs: two Codex findings (6 and 7) and one Claude finding (6)
were follow-on observations, not seeded bugs. This is why the extras must be read by hand.

The `fee_percent` finding is a real bug outside the answer key. The original run found the same one: the hard-bug version computes the fee per item, so when
the item list is empty `service_fee` is never called and a wrong fee percent (21%) slips through without raising `ValueError`. It was not planted on purpose;
afterwards it was added to the hidden check (34 became 35 cases). In the original runs Claude **did mention** the same symptom, but as a side sentence inside the
entry for bug K5 (for example `bill([], 50, ...)`), while Codex split it into its own entry. Read by content, both saw it. The real difference is presentation:
a separate entry is easier for the fixer to notice and accept.

**The real flow (`flow`):**

| Version | Writer | Reviewer | Hidden score before | Findings | Fix | Hidden score after | Total time |
|---|---|---|---|---|---|---|---|
| English, Dec 1 2026 | sonnet | Codex | 35/35 | 0 | skipped | 35/35 | 392.3 s (Codex review 339.4 s; many sessions at once) |
| original Vietnamese | sonnet | Codex | all pass | 0 | skipped | all pass | 119 s |
| original Vietnamese | sonnet | Claude | all pass | 0 | skipped | all pass | 67 s |
| original Vietnamese | haiku | Codex | all pass | 1 (low: accepts a tuple in `eaters`) | accepted 1 | all pass | 147 s |
| original Vietnamese | haiku | Claude | all pass | 1 (low: unhashable element) | accepted 1 | all pass | 110 s |

In the English run the writer (Claude sonnet, 0.148 estimated USD) wrote 21 tests of its own and listed the choices it made where the spec is silent:
it rejects `bool` amounts, it raises for a `fee_percent` out of range even when the item total is 0, and a missing item key raises `ValueError`.
The Codex review ran 2 commands, 61,377 tokens in and 220 out, and found nothing.

**How to read the numbers:**
- On seeded bugs the two reviewers catch the same, hard set included. Claude was about 2 to 3 times faster (36.7 s vs 112.1 s in the English run; 34-38 s vs 71-87 s
  originally). Codex used fewer input tokens. Wall-clock times of the English run were inflated by other sessions on the machine.
- On this task the writer (haiku included) was right from the start, so the reviewer had no real bug to catch. Where it reported anything, it was minor, at "low" severity,
  and the writer **accepted all of it**, adding code that was not needed. In real use, tell the fix step to skip "low" findings, or to accept only findings that
  quote a specific sentence of the spec.
- The sample is very small. These are illustrations, not a ranking of the two tools.

## 8. Extensions

- Swap the roles: Codex writes (`codex exec -s workspace-write`), Claude reviews.
- Two layers of review: call the second reviewer only when the first one reports a "high" finding.
- Replace the seeded bugs with real bugs from your own repo's history: commits that were fixed afterwards.
- Continue with [lesson 5](5-arbitration-and-measuring-reviewers.md) to measure reviewers more carefully and handle disagreement.
