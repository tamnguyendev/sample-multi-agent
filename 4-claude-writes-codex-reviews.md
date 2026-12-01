# Lesson 4 (hybrid): Claude writes, Codex reviews

The fourth lesson combines two tools: **Claude Code writes the code, Codex CLI reviews it**. A Python script acts as the lead,
calling `claude -p` to write or fix and `codex exec` to review. You can also run a control where Claude is the reviewer, then compare
the measurements of the two reviewers on the same task.

Built on Windows, PowerShell. You need: Claude Code logged in, Codex CLI logged in, git, Python 3.11 or newer (the script uses
`tomllib`). Every script uses the standard library only.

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
  set has 6 bugs, the hard set 5). The reviewer reviews that commit and the script compares the findings with the answer file:
  how many bugs were caught, how many extra items were reported.
- **`flow`**: the real flow in the diagram above.
- **`rescore`**: re-compares a finished `benchmark` run with the answer file, with no AI call.

**Use it when:**
- The change is risky (money, permissions, data) and the spec has details that are easy to misread.
- You want a cheap review step (about 1 minute) before merging, with no human needed.

**Do not use it when:**
- The task is small, the spec is clear and a good test suite already exists. The measurements in section 6 show that in that case the
  writer gets it right the first time, the reviewer only reports minor things, and the extra fix step adds code that is not needed.

## 2. Setup

```powershell
where.exe claude
codex --version
codex login status
python --version
```

When it finishes you should see the path of `claude`, the Codex CLI version, a "Logged in" line, and Python 3.11 or newer. If
`codex` is not on PATH, the script looks for `%LOCALAPPDATA%\Programs\OpenAI\Codex\bin\codex.exe`.

## 3. The files of the lesson

```text
4-claude-writes-codex-reviews\
  run.py                  lead: orchestrates write / review / fix, scores, prints the table
  starter\                starting repo: SPEC.md (the spec), split_bill.py (empty stub), AGENTS.md, CLAUDE.md
  prompts\                task prompts: write.md, review.md (shared by Codex and Claude), fix.md
  seeded-bugs\split_bill.py       version with 6 obvious bugs seeded
  seeded-bugs-hard\split_bill.py  version with 5 detailed bugs (the code looks careful, the docstrings state the spec correctly)
  hidden-checks\          hidden check with 35 cases, answer files, the correct version (the writer and the reviewer never see them)
```

The task: a module that splits a group bill in VND. It has an even split with a remainder, a weighted split by largest fractional
part, a service fee rounded half up, and it must not modify the caller's data. The spec is small but has many places to go wrong.

Check the hidden check before running:

```powershell
cd <lesson-folder>\4-claude-writes-codex-reviews
python -I hidden-checks\hidden_check.py hidden-checks\split_bill_reference.py
python -I hidden-checks\hidden_check.py seeded-bugs-hard\split_bill.py
```

`Passed 35/35` for the correct version and `Passed 27/35` for the hard-bug version means it works. (The easy-bug version scores
`Passed 24/35`; the empty starter stub scores `Passed 0/35`, failing cleanly with no crash.)

## 4. Running it

Measure the reviewer on the hard bug set (each command makes a fresh run; `--name` must not repeat):

```powershell
python -I run.py benchmark --set hard --reviewer codex  --name hard-codex-1
python -I run.py benchmark --set hard --reviewer claude --name hard-claude-1
```

The real flow (Claude writes, Codex reviews, Claude fixes), and the control with Claude reviewing:

```powershell
python -I run.py flow --reviewer codex  --name flow-codex-1
python -I run.py flow --reviewer claude --name flow-claude-1
```

Common parameters: `--claude-model haiku` (the writer's model), `--claude-review-model sonnet`, `--codex-model <name>`
(default: taken from `~/.codex/config.toml`), `--codex-effort medium`, `--timeout 900` (seconds cap per session).

When it finishes you should see:
- `benchmark`: a `Caught x/5 seeded bugs` line, a CAUGHT/MISSED table per bug, then a line with the reviewer's measurements.
- `flow`: four steps `1/4` to `4/4`, the hidden score before and after the fix.
- No line `WARNING: The reviewer dirtied the repo`.

Logs are in `runs\<name>.lead\`, outside the repo. If you edit the matching rules in `hidden-checks\answers*.json`, re-score without
any AI: `python -I run.py rescore --name hard-codex-1 --set hard`.

The keyword lists in the answer files were tuned on reviewer reports written in Vietnamese, in the original version of this lab.
They were not re-run against English reports. The line-number rule (same function and a line within one line of the bug) does
not depend on language, but treat keyword-only matches in English as unverified and read the "extra findings" by hand.

## 5. The important parts of `run.py`

**Codex reviews read-only, isolated from the machine's configuration:**

```text
codex exec -s read-only --ephemeral --ignore-user-config -m <model> -c model_reasoning_effort="medium"
           -c windows.sandbox="<value from config.toml>" -C <repo> --json -o <answer.md> -
```

- `-s read-only`: the sandbox blocks writes. Codex can still run `git diff` and `python -B -c` to test a hypothesis.
- `--ignore-user-config`: does not load the plugins, MCP servers and trusted-project list from your configuration. This matches
  `--setting-sources project` on the Claude side.
- On Windows you must put `windows.sandbox` back, because `--ignore-user-config` drops that line too (see section 7).
- The trailing `-`: the prompt is read from stdin. The script writes the prompt to stdin and closes it.
- `--json`: JSONL events; the script counts commands and tokens from `turn.completed`. `-o` writes the final answer to a file.

**Claude reviews read-only:** `--allowedTools Read Grep Glob "Bash(git diff:*)" "Bash(git log:*)" "Bash(git show:*)"
"Bash(python -B -c:*)"` together with `--disallowedTools Edit Write NotebookEdit`. One argument per rule.

**The same review prompt** (`prompts\review.md`) for both sides. The answer ends with one JSON block holding `file`, `line`,
`function`, `description`, `severity`, so the script can read and compare it.

**Fixing in the same session that wrote the code** (`claude -p --resume <session_id>`): the writer remembers why it wrote the code
that way, so it decides for itself whether to accept or reject each finding.

## 6. Measurements from the real run

> All measured numbers (times, tokens, USD, scores) come from runs of the original Vietnamese version of this lab
> (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0, Nov 30 - Dec 1 2026). They were not re-run on this English
> version, so prompts, identifiers and file names quoted in run excerpts are translated.

Nov 30 2026, same machine. Claude Code 2.1.332, the Claude reviewer is sonnet. Codex CLI 0.171.0, model gpt-6-astra, effort
medium. Codex ran on a ChatGPT plan so there is no USD estimate; Claude reports estimated USD. Each configuration ran twice, so
these numbers are illustrative.

**Measuring the reviewer (`benchmark`):**

| Bug set | Reviewer | Caught | Time | Commands | Tokens in / out | USD | Extra items |
|---|---|---|---|---|---|---|---|
| Easy (6 bugs) | Codex | 6/6, 6/6 | 78, 97 s | 3-4 | 80-82 thousand / 1.8-1.9 thousand | - | 1-2: number types, item missing a key |
| Easy (6 bugs) | Claude | 6/6, 6/6 | 43, 36 s | 2 | 121 thousand / 2.9 thousand | 0.21; 0.11 | 1: item missing a key |
| Hard (5 bugs) | Codex | 5/5, 5/5 | 87, 71 s | 3-5 | 62-82 thousand / 1.7-2.2 thousand | - | 3, of which **1 real bug outside the answer file** in both runs |
| Hard (5 bugs) | Claude | 5/5, 5/5 | 34, 38 s | 2-3 | 120-166 thousand / 3.4-3.5 thousand | 0.11; 0.12 | 2: item missing a key, number types |

The real bug outside the answer file that Codex caught: the hard-bug version computes the fee per item, so when the item list is empty
`service_fee` is never called, and a wrong fee percent (21%) slips through without raising `ValueError`. I did not plant this on
purpose. Afterwards I added this case to the hidden check (34 became 35 cases).

Correction (after re-reading the logs): Claude **did mention** the same symptom in both runs, but as a side sentence inside the entry
for bug K5 ("when items is empty, `fee_percent` is not validated", for example `bill([], 50, ...)`). Codex split it into its own
entry, with the example percent 21. So "Codex caught it, Claude did not" is only true if you count separate entries; read by content,
both saw it. The real difference is presentation: a separate entry is easier for the fixer to notice and accept.

**The real flow (`flow`):**

| Writer | Reviewer | Hidden score before | Findings | Fix | Hidden score after | Total time |
|---|---|---|---|---|---|---|
| sonnet | Codex | all pass | 0 | skipped | all pass | 119 s |
| sonnet | Claude | all pass | 0 | skipped | all pass | 67 s |
| haiku | Codex | all pass | 1 (low: accepts a tuple in `eaters`) | accepted 1 | all pass | 147 s |
| haiku | Claude | all pass | 1 (low: unhashable element) | accepted 1 | all pass | 110 s |

**How to read the numbers:**
- On seeded bugs the two sides catch the same, hard set included. Claude is about 2 times faster. Codex uses fewer input tokens.
- The only difference on the hard set is how one consequential bug is reported: Codex split it into its own entry 2 out of 2 times;
  Claude mentioned it as a side sentence in the K5 entry 2 out of 2 times (see the correction above). By content the two are equal.
  The sample is very small.
- On this task the writer (haiku included) was right from the start, so the reviewer had no real bug to catch. They reported minor
  things at "low" severity, and the writer **accepted all of them**, adding code that was not needed. In real use, tell the fix step
  to skip "low" findings, or to accept only findings that quote a specific sentence of the spec.

## 7. What was tried, what broke, what fixed it

| What broke | Symptom | Fix |
|---|---|---|
| `--ignore-user-config` on Windows | Codex returns "blocked by policy", cannot read any file, then reports "cannot determine" | Put back `-c windows.sandbox="<old value>"`; `run.py` reads this value from `config.toml` itself |
| Codex waits on stdin | A "Reading additional input from stdin..." line, then it hangs when run from a script | Pass the prompt through stdin with the argument `-`, then close stdin |
| The machine's default effort is xhigh | The review is slow and expensive | Set it explicitly: `-c model_reasoning_effort="medium"` |
| The writer's `__pycache__` | The script says the reviewer "dirtied the repo" | A `.gitignore` in `starter`, and compare the git state before and after the review |
| `--allowedTools` merged into one string | A rule like `Bash(git diff:*)` with a space inside is split wrongly | One argument per rule |
| PowerShell 5.1 `Set-Content -Encoding utf8` | Writes a BOM, `json.loads` fails with "Unexpected UTF-8 BOM" | Write files with Python or an editor, not `Set-Content` |
| Matching rules too loose | One finding counted for two bugs | Each finding matches at most one bug, preferring the nearest line (within 1). A human still reads the "extra" items |

## 8. Extensions

- Swap the roles: Codex writes (`codex exec -s workspace-write`), Claude reviews.
- Two layers of review: call the second reviewer only when the first one reports a "high" finding.
- Replace the seeded bugs with real bugs from your own repo's history: commits that were fixed afterwards.
