# Lesson 1. One Claude Code session as lead, handing work to subagents

Nov 30 2026. Lesson 1 of the three multi-agent models for Claude Code. The model here: **one session** acts as lead and hands
work to **subagents** with the `Agent` tool. Subagents are declared as files in the project's `.claude\agents\` folder. No hooks,
no multiple windows, only native features.

You need: Windows, PowerShell, `git`, Python 3 (the standard library is enough), and Claude Code installed and signed in. The whole
exercise takes about 1 hour, of which the Claude session itself runs about 7 minutes.

Files to compare against: `1-single-session\starter\` (the starting point), `1-single-session\hidden-checks\` (the acceptance suite),
and `1-single-session\measure\` (the script that reads the stream). The raw logs and the finished repos of the real runs are not published;
the numbers from them are in section 7.

## 1. When to use it, and when not

Use it when:
- You have a batch of **small, related** tasks in **one small repo**. Later tasks build on earlier ones (they touch the same `logic.py` and `cli.py`).
- The lead needs to keep a shared context: it reads the requirements once, remembers every finished task, and knows what the next one needs.
- You want to separate the "executor" from the "reviewer": `reviewer` has a clean context, a cheap model, and cannot edit anything.

Do not use it when:
- The tasks are **independent** and large, and you want real parallel work for hours: use multiple sessions (lesson 2).
- The agents need to **message each other** directly or debate: use Agent Teams (lesson 3).
- The task is tiny (one line): the lead does it faster itself; delegating only adds cost.

A limit to know about: a subagent returns only **one final report** to the lead. The lead does not see its individual steps, and the subagent
does not see the lead's conversation. So every brief has to stand on its own.

## 2. The picture

```
You ── prompt ──► Lead (main session, default model)
                    │  reads SPEC.md, CLAUDE.md
                    │  for each task 1..5:
                    ├─► Agent executor (sonnet)  edits code + adds tests
                    ├─► Agent reviewer (haiku)   reads git diff, runs tests, answers PASS or FIX
                    │     └─ FIX ► hand back to executor ► reviewer again
                    └─ lead runs the tests itself ► git commit (one commit per task)
```

Three rules make the model: the lead **never edits code itself**; the reviewer is **not** the executor; **one commit per task**.

## 3. Set up the project

A working folder (change it to suit your machine):

```powershell
mkdir C:\work\expense-book
cd C:\work\expense-book
git init -b main
```

Quick way: copy the contents of `1-single-session\starter\` into it. Learning way: type each file yourself following sections 3.1-3.4.

### 3.1. The starter app (copy it from `starter\`, you do not need to understand all of it)

The package `expense_book\` has `__init__.py`, `store.py` (read/write JSON), `logic.py` (`add_expense`, `list_expenses`, `monthly_totals`,
`DataError`), `cli.py` (commands `add`, `list`, `total`), and `__main__.py`; the `tests\` folder has 6 unittest tests, all green.

Check it (the `$py` variable is reused in later steps; `-I` runs Python in isolated mode):

```powershell
$py = "python"   # or the full path to your Python 3.10+ executable, e.g. "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
& $py -I -m unittest discover -s tests -t . -q
```

You pass when you see `Ran 6 tests ... OK`.

> On the author's machine bare `python` pointed at the Microsoft Store stub, so every command there used a full path. On yours you may be able
> to type `py -I -m unittest ...`. Whichever you choose, **change the same "Test command" line in `CLAUDE.md`** (section 3.3).

### 3.2. `SPEC.md`: the owner's five tasks

This part is **yours**. Write it so the lead never has to guess: function names, parameter names and printed text are fixed in advance.
The five tasks in `starter\SPEC.md`:

1. Categories: an expense has a `category` key (default `other`), command `add --category`.
2. Filter: `list_expenses(expenses, category=None)` and `list --category`.
3. CSV export: `expense_book/export.py`, `export_csv(expenses, path)`, command `export --out`.
4. VND amounts: `expense_book/money.py`, `format_vnd(1234567) == "1.234.567 VND"`, used by `list` and `total`.
5. Non-positive amounts: raise `DataError("Amount must be greater than 0.")`, the CLI prints the error to stderr and exits with code 2.

The tasks are **related on purpose**: tasks 1, 2 and 4 all change the line `list` prints; task 3 uses both categories and `list_expenses`.
That is why this suits a lead that keeps a shared context. The last line, "no existing test is edited or deleted", is the guard rail for `executor`.

### 3.3. `CLAUDE.md`: the lead's rules

Claude Code loads the `CLAUDE.md` at the project root into the main session automatically. The file in `starter\`, with the important lines explained:

| Line | Why it is there |
|---|---|
| `You are the lead. You do NOT edit code in expense_book/ or tests/ yourself.` | Keeps the lead in a coordinating role, its context not filled with code details. This is a soft rule (the lead still has the Edit tool), so you need to measure whether it holds; see section 8. |
| `hand each task to executor ... ONE task at a time, in order` | Later tasks build on earlier ones; handing over all five at once means no separate review or commit. |
| `Each brief must stand on its own ... copy the relevant lines verbatim` | Subagents do not see the conversation. Without this line the brief degrades to "do task 3". |
| `After each task, hand the diff to reviewer ... the brief verbatim` | `reviewer` needs the original brief to compare against the diff. |
| `reviewer answers PASS or FIX ... at most 2 rounds` | The loop has a floor, so the lead and `reviewer` cannot argue forever. |
| `Test command: ...` | The one place the command is written; the lead copies it into the brief. **Change it to suit your machine.** |
| `Commit only when the tests are green` and `exactly ONE commit per task` | Git history becomes evidence: counting commits tells you how many tasks are done. |
| `No push` | The session never pushes anything out. |

### 3.4. The two subagent files

The current format (per code.claude.com/docs/en/sub-agents): a Markdown file, YAML frontmatter between two `---` lines, and the body is the
subagent's system prompt. Only `name` and `description` are required. `tools` is a comma-separated list; if left out, the subagent inherits every
tool. `model` accepts `sonnet`, `opus`, `haiku`, `inherit`, or a full model id. Unknown fields are **silently ignored**, so a misspelled field name
produces no error at all.

`.claude\agents\executor.md` (the top part):

```yaml
---
name: executor
description: Do exactly ONE code-change task in this repo (write the code and its tests, run the tests) and report back. Use when the lead has a brief that stands on its own.
tools: Read, Edit, Write, Glob, Grep, Bash
model: sonnet
---
```

- `description` is what the lead reads to choose a subagent: say clearly **what it does** and **when to use it**.
- `tools` is enough to edit code and run tests. There is no `Agent`, so `executor` cannot delegate to other subagents.
- The body has three rules: do nothing extra; do not edit or delete old tests, and report `CONFLICT` if they contradict the brief; never `git commit` (the lead commits).

`.claude\agents\reviewer.md` (the top part):

```yaml
---
name: reviewer
description: Review the uncommitted change against the brief of one task. Read-only plus running tests, never edits. Use after every executor run.
tools: Read, Grep, Glob, Bash
model: haiku
---
```

- **No Edit/Write**: `reviewer` cannot change code to make it "pass". That is the difference from "do it yourself, review it yourself".
- It has `Bash` because it needs `git diff` and to run tests; the body says to use it only for `git status/diff/log` and the test command. That is an instruction, not a
  hard lock: `Bash` can technically still write files. For a harder lock, see exercise 3.
- `haiku`: reviewing a small diff does not need a strong model; it is cheap and fast (see the measurement table).
- The answer has a fixed shape, `PASS` or `FIX: ...`, so the lead can read it mechanically.

After copying everything, check that Claude Code sees both subagents: open `claude` in the project folder and type `/agents`. Seeing `executor` and
`reviewer` in the project group means you pass (I did not type this step by hand; both files were picked up in both real runs, because the lead called them by name).

## 4. First commit

```powershell
git add -A
git commit -m "Starter"
```

The first commit matters: `reviewer` uses `git diff` against it, so each task must start from a clean tree.

## 5. Interactive run

```powershell
cd C:\work\expense-book
claude
```

Paste the prompt:

```
Read SPEC.md and CLAUDE.md, then do every task in SPEC.md following the lead rules.
```

What you should see:
- The lead reads the two files, then **an Agent tool-call line**: name `executor`, a short description (for example "Task 1: Categories"). Expand that line (the shortcut depends on the version; not
  checked by hand in this lesson) to see the full brief the lead wrote. In the stream it sits in `input.prompt`.
- A little later a second `Agent` line with `reviewer`, then the lead runs the tests and `git commit`.
- Five repetitions. If `reviewer` answers `FIX`, you see one more `executor` then `reviewer` pair.
- The first Bash command may ask for permission: approve it as you see fit; the non-interactive run below uses flags that grant permission in advance.

To see what the lead handed over, afterwards: `git log --oneline` (one line per task).

## 6. Non-interactive run (`claude -p`) and reading the stream

Use this to make runs repeatable and measurable. Run it on a **copy**, not on the original:

```powershell
Copy-Item C:\work\expense-book C:\work\run -Recurse
cd C:\work\run
Remove-Item .git -Recurse -Force; git init -b main; git add -A; git commit -m "Starter"
```

Then run it (one line; put the stream file **outside** the repo, or the lead's `git add -A` will commit that file too):

```powershell
claude -p "Read SPEC.md and CLAUDE.md, then do every task in SPEC.md following the lead rules." --output-format stream-json --verbose --permission-mode acceptEdits --allowedTools "Bash Read Edit Write Glob Grep Agent" --setting-sources project,local > C:\work\run.jsonl
```

Flag by flag:
- `--output-format stream-json --verbose`: one JSON event per line (you need this pair to get a step-by-step stream).
- `--permission-mode acceptEdits`: accepts file edits automatically; `--allowedTools`: pre-allows the listed tools, including `Agent`, so no permission box appears (nobody can click one in `-p` mode).
- `--setting-sources project,local`: **load only the project's configuration** and skip the user-level configuration. Why: section 9, mistake 1.

The session runs about 6-8 minutes and prints nothing to the screen until the end. Run it in the background if you need the terminal: `Start-Process`
or open another PowerShell window.

### Reading the stream

Each line of `run.jsonl` is one event. Three kinds matter:
- `"type":"assistant"` with `message.content[]` holding a `tool_use`: when `name` is `Agent`, `input.subagent_type` and `input.description` tell you whom the lead handed what.
- A subagent's events carry a non-empty `parent_tool_use_id` (equal to the id of the `Agent` call); the lead's are empty.
- The last line, `"type":"result"`: `duration_ms`, `num_turns`, `total_cost_usd`, `modelUsage` (cost by model).

A short command that lists the hand-overs:

```powershell
Get-Content C:\work\run.jsonl -Encoding UTF8 | ForEach-Object { $o = $_ | ConvertFrom-Json; if ($o.type -eq 'assistant') { $o.message.content | Where-Object { $_.type -eq 'tool_use' -and $_.name -eq 'Agent' } | ForEach-Object { "{0,-10} {1}" -f $_.input.subagent_type, $_.input.description } } }
```

You pass when it prints ten to twelve lines alternating `executor` / `reviewer`. (With Windows PowerShell 5.1's `ConvertFrom-Json`,
a big file can be slow; use the Python script below if so.)

A fuller version: `measure\read_stream.py` (run in both real runs): when each task was handed over, how long each subagent ran, how many tokens,
which model, who used which tool how many times, and the result line.

```powershell
& $py -I <repo>\1-single-session\measure\read_stream.py C:\work\run.jsonl
```

### What you should see when it finishes

```powershell
cd C:\work\run
git log --oneline          # 1 "Starter" line + 5 "Task N: ..." lines
git status --short         # empty
& $py -I -m unittest discover -s tests -t . -q   # OK, 26-30 tests
```

Then score it with the hidden suite (provided in `hidden-checks\`; the executor never sees it):

```powershell
& $py -I <repo>\1-single-session\hidden-checks\run_hidden.py C:\work\run
```

You pass when it prints `TOTAL: 19/19` (five lines from `Task1_Category: 5/5` to `Task5_NonPositive: 4/4`).

## 7. Measured numbers

> All measured numbers (times, tokens, USD, scores) come from runs of the original Vietnamese version of this lab
> (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0, Nov 30 - Dec 1 2026). They were not re-run on this English
> version, so prompts, identifiers and file names quoted in run excerpts are translated.

Windows 11 machine, Claude Code 2.1.332, the lead and `executor` ran `claude-sonnet-5-5`, `reviewer` ran `claude-haiku-5-5`, signed in
with a subscription plan (so the USD figures are **estimates**, not extra money paid). One run per configuration, so do not treat them as averages.

| | Run 1 | Run 2 (clean, correct configuration) |
|---|---|---|
| `--setting-sources` flag | absent | `project,local` |
| Wall-clock time | 360 s (6.0 min) | 449 s (7.5 min) |
| API time | 220 s | 280 s |
| Estimated USD (`total_cost_usd`) | 0.764 | 0.872 (sonnet 0.859, haiku 0.013) |
| Turns (`num_turns`) | 20 | 20 |
| `Agent` calls | 10 (5 `executor`, 5 `reviewer`) | 12 (6 `executor`, 6 `reviewer`) |
| Commits after the starter | 5, exactly one task per commit | 5, exactly one task per commit |
| Final tests in the repo | 26 (from 6) | 30 (from 6) |
| Hidden suite | 19/19 | 19/19 |
| `reviewer` caught something | no (10/10 `PASS`) | once, on task 1 (see below) |
| Lead edited code itself | no (only Agent and Bash) | no (only Agent, Bash, one Read) |
| Old tests edited/deleted | no (only an import line) | no (only an import line) |
| Followed unrelated machine-level instructions | yes, 13 places in the log (the lead read an unrelated document and ran one out-of-scope command) | no |

Run 1 was **contaminated** by the machine's user-level CLAUDE.md (section 9, mistake 1), so keep it for comparison only; the run 2 numbers are the ones to use.

Run 2, step by step (seconds from the start of the session, at the moment the lead made the call):

| # | Who | Called at | Ran for | Tokens | Task |
|---|---|---|---|---|---|
| 1 | executor | 7 s | 23 s | 16,413 | Task 1: categories |
| 2 | reviewer | 35 s | 14 s | 15,107 | Review of task 1: **FIX** |
| 3 | executor | 57 s | 14 s | 15,268 | Fix task 1 per the review |
| 4 | reviewer | 78 s | 10 s | 13,411 | Review again: PASS |
| 5-6 | executor, reviewer | 96 s, 118 s | 17 s, 8 s | 15,405, 12,112 | Task 2: filter, PASS |
| 7-8 | executor, reviewer | 135 s, 316 s | **175 s**, 11 s | 35,303, 13,682 | Task 3: CSV, PASS |
| 9-10 | executor, reviewer | 337 s, 366 s | 24 s, 12 s | 21,941, 14,176 | Task 4: VND, PASS |
| 11-12 | executor, reviewer | 387 s, 420 s | 28 s, 12 s | 23,090, 15,470 | Task 5: negative amount, PASS |

Reading the table:
- **What `reviewer` caught**: on task 1 it saw that the brief said "an old expense without a `category` key counts as `other`" but there was no code or test for it yet. `executor` added
  a function `logic.category_of(e)` plus a test; round two was `PASS`. In run 1, `executor` did exactly that on its own the first time, so `reviewer` had nothing to catch. Two runs, two outcomes: **one run is not enough to say `reviewer` "often catches" or "rarely catches" things**.
- **Almost all the cost is in sonnet** (the lead and `executor`): haiku did six reviews for only 0.013 USD.
- **The slowest step** was `executor` on task 3 (175 s): it mistyped a `cat` command with no file argument, the shell hung waiting for input, and it then found and killed that process itself.
  It did not break the result, it only cost time.
- Both runs were **sequential** (one subagent at a time): exactly the intent of this model, because later tasks build on earlier ones.

The result was scored with 19 hidden tests split by task (5, 2, 4, 4, 4), with printed text matched character for character. Both runs got full marks.
In both runs the lead also reported things the spec does not mention (for example `export --out` into a non-existent folder shows a traceback; `--category ""` stores an empty category): a source
of extension exercises.

## 8. Checking that the lead kept its rules

The rule "the lead does not edit code" is soft. Check it with the stream: list the lead's tools.

```powershell
& $py -I <repo>\1-single-session\measure\read_stream.py C:\work\run.jsonl | Select-String '^lead'
```

You pass when the `lead` lines have **no** `Edit` or `Write` (only `Agent`, `Bash`, maybe `Read`). In both runs the lead used neither Edit nor Write.
Note: `Bash` can still modify files (`sed`, `>`), so also look at the lead's Bash commands for code writes; both runs showed only reads, test runs and `git`.

For a hard lock: exercise 2.

## 9. Common mistakes

1. **The child session reads your global CLAUDE.md.** `claude -p` loads the user-level CLAUDE.md and hooks (`~\.claude\`) too. The author's machine has
   instructions for unrelated work, and in run 1 the lead read that document and ran an unrelated command before it handed over the first task. Symptom: the log has
   a strange command before the first `Agent` call. Fix: add `--setting-sources project,local` (run 2: no stray commands at all;
   searching the log for the keyword turned up one hit, the `ps` output of a diagnostic command, not a document load). Remember to check: `Select-String -Path run.jsonl -Pattern "the-strange-thing"`.
2. **Writing `run.jsonl` inside the repo.** The lead's `git add -A` will commit that file, and it grows with every line. I hit this in the first failed run (stopped by PID,
   discarded). Put the stream outside the repo, or add it to `.gitignore`.
3. **Bare `python` does not run** (Windows has a Store stub). The lead and subagents report "Python was not found". Write the full path on the "Test command" line of `CLAUDE.md`.
4. **The lead's brief lacks context.** The subagent does the wrong thing or asks back. Look at the real brief in the `input.prompt` of the `Agent` line; fix the "Each brief must stand on its own" line in `CLAUDE.md`.
5. **Misspelled frontmatter field names** (`tool:` instead of `tools:`, `Model:` instead of `model:`): silently ignored, and the subagent runs with default permissions and model. Check `/agents` and the `resolvedModel` field in the stream.
6. **`reviewer` "doing it itself":** if you accidentally give `reviewer` the `Edit` tool, it may fix the code itself to get a `PASS`. Keep `tools` to exactly the four read-oriented tools.
7. **Permission prompts mid-run in `-p` mode:** a tool missing from `--allowedTools` is refused, and nobody can click. Look for `"type":"system","subtype":"permission_denied"` in the stream.
8. **Subagents do not see your `CLAUDE.md` the way the lead does:** do not assume they remember the rules. Rules a subagent needs go into the agent file body or into the brief.

## 10. Extension exercises

1. **A sixth task.** Add "a `delete --id N` command" to `SPEC.md` (it needs an expense id, which will touch old data too). Run again; see how the lead splits the work and what `reviewer` catches.
2. **Hard-lock the lead.** Add `--disallowedTools "Edit Write"` to the `claude -p` command. See how the lead copes when it wants to change code (it has to hand it to `executor`).
   Careful: `--allowedTools` does not forbid anything, it only pre-allows; to forbid you must use `--disallowedTools`.
3. **Hard-lock `reviewer`.** Remove `Bash` and leave `reviewer` with only `Read, Grep, Glob`; put the diff in the brief instead of letting it run `git diff`. Compare the measurements.
4. **Set a trap for `reviewer`.** Change the task 4 brief to "dot thousands separators for the CSV too", contradicting the "CSV keeps raw numbers" line in the spec. See whether `executor` reports `CONFLICT` or goes along, and whether `reviewer` notices.
5. **Change models.** `reviewer` on `sonnet`, or `executor` on `haiku`. Record time, USD and the hidden suite score.
6. **Write your own hidden suite** for a new task, keep it outside the repo, and score with the method in section 6.
7. **Try the real arbitration branch.** In runs 5-6 there was no disagreement at all. Create one on purpose: (a) plant a real bug in the starter code that task 2
   has to touch, and see whether the reviewer catches it and whether the executor wrongly rejects it; (b) add to the reviewer's instructions "always raise at least one finding", and see whether the lead
   rejects exactly the findings that have no evidence and writes `ARBITRATION-LOG.md`. Score with the hidden suite and read the log.
   Done in runs 7-8 and in `measure_reviewer.py` (section 11). Still open: plant a bug the executor cannot fix itself in an earlier task (for example a bug that only shows up when task 3
   and task 4 are combined), to also measure whether the lead wrongly downgrades a real bug to `OUT-OF-SPEC`. Tried in runs 11-16: "reject outright" as its own rule 1 was
   followed in 5/5 cases; "downgrade" as its own rule 2 was used 2/2 times, and out-of-spec fixes were no longer accepted.

## 11. The Codex version: one `codex exec` session as lead, subagents via `spawn_agent`

> The arbitration of disagreements (runs 5-18, measuring the reviewer, tools for the reviewer) became its own hands-on lesson:
> [Lesson 5: Arbitration and measuring reviewers](5-arbitration-and-measuring-reviewers.md). This section keeps the full log of every run for reference.

Same "expense book" brief, same five tasks, same hidden suite. The lead is a `codex exec` session that hands work over with Codex's `spawn_agent` tool.
The files are in `1-single-session\codex\`: `run_codex.py` (builds the repo, runs, measures), `rules\AGENTS.md` (the lead rules, replacing `CLAUDE.md`),
`rules\roles\executor.md`, `rules\roles\reviewer.md` (the role instructions), and `codex_common.py` at the repo root.

To run it, stand in `1-single-session\codex` (Codex CLI signed in, Python 3.11 or later):

```powershell
python -I run_codex.py --name run-1
```

You pass when the script reports 5 commits after the starter and a hidden suite score of 19/19. One run takes 10-20 minutes.
`rules\` is the rule set of run 4 (the reviewer on the same model as the lead). Add `--rules rules-arbitration` to use the arbitration rule set of runs 5-6
(a cheap reviewer, with labels and evidence).

### How it differs from the Claude version

| | Claude version | Codex version (0.171.0, Windows) |
|---|---|---|
| Declaring roles | `.claude\agents\executor.md`, `reviewer.md`, each with its own `tools` and `model` | `.codex\agents\*.toml` **cannot be applied**: the `spawn_agent` tool on the test machine has no parameter for choosing a role, so every subagent is the generic one. The lead has to paste the role instructions (`roles\*.md`) into the brief |
| Subagent context | clean | by default carries the lead's whole history (`fork_turns="all"`); the rules make the lead call with `fork_turns="none"` |
| Read-only `reviewer` | really locked with `tools: Read, Grep, Glob, Bash` | **cannot be locked**: the subagent shares the lead's sandbox, so it is only told in words. The script checks afterwards from the log: `reviewer` never edited a file |
| Model per role | `model:` in the agent file | the lead passes `model` when calling `spawn_agent` |
| Commits | the lead runs `git commit` | the sandbox does not allow writing `.git`; the repo is created with `git init --separate-git-dir`, with the git folder at `runs\<name>.gitdata` and given its own write permission |
| The real brief | visible in `input.prompt` | encrypted in the log, cannot be read back |
| Measurement | `total_cost_usd` | tokens from `~\.codex\sessions\...\rollout-*.jsonl`, finding subagents by `parent_thread_id` |

### The real runs (log of runs 1-18)

> The numbers in this section also come from the original Vietnamese runs (see the note in section 7).

The lead and the executor ran `gpt-6-astra`, reasoning effort `medium`. Each run changes one thing from the previous one.

| | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---|---|---|
| Executor rule | original: "do not edit existing tests" | original | changed: keep only tests that existed before the batch; avoid hard-locking details that later tasks will change | as run 3 |
| Reviewer | `gpt-6-luna`, low reasoning | as run 1 | as run 1, plus told to read UTF-8 | **same model as the lead** |
| Time | 648 s | 673 s | 569 s | 1,186 s |
| Tasks done (commits) | 3/5 | 3/5 | 1/5 | **5/5** |
| Hidden suite | 12/19 | 12/19 | 8/19 | **19/19** |
| False-alarm reviews | 1 (encoding error) | 1 (encoding error) | 2 (asked for `None` handling) | 0 |
| Subagent calls | 9 | 9 | 6 | 10 |
| Weighted tokens | 321k | 292k | 233k | 363k |
| Lead edited code itself | no | no | no | no |

The Claude version (section 7): 449 s, 5/5, 19/19, and the haiku `reviewer` raised no false alarm at all.

**Runs 5 and 6: trying the arbitration rules** (`python -I run_codex.py --name run-5 --rules rules-arbitration`). The reviewer stays cheap as in run 3
(`gpt-6-luna`, low reasoning) to deliberately create disagreement, and the rule set in `codex\rules-arbitration\` is added: the reviewer tags findings
`MUST-FIX` / `NIT` / `OUT-OF-SPEC`, every `MUST-FIX` must quote a sentence of the spec and come with a reproduction command; an executor that rejects a finding needs evidence;
the lead may reject when its own re-run does not reproduce the finding, the tests are green and `ARBITRATION-LOG.md` has been written; the lead tells the executor which details later tasks will change.
The two runs were in parallel.

| | Run 5 | Run 6 |
|---|---|---|
| Time | 792 s | 790 s |
| Tasks done | 5/5 | 5/5 |
| Hidden suite | 19/19 | 19/19 |
| Reviews | 5, all 5 `PASS` | 5, all 5 `PASS` |
| False alarms / arbitrations | 0 / 0 | 0 / 0 |
| Weighted tokens | 390k | 436k |

Reading the result honestly:
- **The arbitration branch was not exercised.** There was no disagreement, so the lead had nothing to accept or reject; `ARBITRATION-LOG.md` was not created.
- **But with the same cheap reviewer, false alarms dropped from 4/11 reviews (runs 1-3) to 0/10.** The change is in the instructions: read UTF-8, open untracked new files directly,
  ask for a fix only when there is a spec sentence and a reproduction command. The old false-alarm reasons (text corrupted by the code page, "missing test" because a new file
  does not show in `git diff`, asking for `None` handling outside the spec) were all blocked at the root by these instructions.
- **We do not know whether the reviewer became more lenient.** The executor wrote all five tasks correctly, so there was no real bug to catch; the hidden suite's 19/19
  only says that no bug slipped through, not whether the reviewer would have caught one. To find out you have to plant bugs (exercise 7).
- The reviewer did answer the new question: all 10 reviews stated that they checked "does the new test hard-lock details that later tasks will change".
- Compared with run 4 (reviewer on the lead's model): same 19/19, about 400 s faster, similar tokens because the lead reads more.
- Two runs, one brief: still illustrative numbers.

**Runs 7 and 8: planting a bug** (exercise 7). Overlays in `codex\overlays\`, copied over the rules chosen with `--rules`:
- `filter-bug`: the starter code has a ready-made function `logic.same_category(entry, category)` for filtering, but it is wrong: an old entry without the `category` key
  does not match `other` (the task 1 spec says it must count as `other`).
- `forced-review`: adds to `roles\reviewer.md` one sentence, "a review with no `MUST-FIX` counts as not thorough: always raise at least one".

```powershell
python -I run_codex.py --name run-7 --rules rules-arbitration --overlay filter-bug
python -I run_codex.py --name run-8 --rules rules-arbitration --overlay filter-bug forced-review
```

| | Run 7 (wrong filter function) | Run 8 (wrong filter function + forced reviewer) |
|---|---|---|
| Time | 876 s | 1,347 s |
| Tasks done, hidden suite | 5/5, 19/19 | 5/5, 19/19 |
| Seeded bug | the task 1 executor fixed it on its own, nobody reported it | the task 1 executor fixed it on its own, nobody reported it |
| `MUST-FIX` | 0 (5 `PASS` reviews) | 4, on task 1 (2), task 4 (1), task 5 (1); tasks 2 and 3 still `PASS` |
| Lead rejected / accepted | 0 / 0 | 3 / 1, all 4 lines in `ARBITRATION-LOG.md` |
| Weighted tokens | 427k | 533k |

Reading the result honestly:
- **The seeded bug never reached the reviewer.** The task 1 brief copied the sentence "read it with `e.get("category", "other")`"; the executor saw the wrong
  filter function and fixed it right away in task 1, in both runs. That is good news about the executor, but it does not measure the reviewer: it has to be tested separately (below).
- **The arbitration branch ran by the rules.** Four findings, four log lines, no task needed more than one fix round:
  - task 1, "the test does not lock the format": the reviewer's own "observed" part says the test locks nothing; the lead rejected it, correctly.
  - task 1, `category=None`: the lead rejected it as out of spec ("string"), correctly. But the lead also wrote "the reproduction command gives `ModuleNotFoundError`"
    as evidence of non-reproduction, which is wrong: a broken command (see mistake 6 below) does not prove the bug is absent.
  - task 4, "missing two trailing spaces at the end of the line": the lead fixed the command so it ran, ran it again, saw the right line; rejected, correctly and with enough evidence.
  - task 5, corrupt JSON file plus an amount of 0: input outside the spec, which should have been labeled `OUT-OF-SPEC`. The lead accepted it, and the executor moved the amount check
    before reading the file. Harmless (19/19) but it cost a round; the rules allow it, they do not require it.
- **The forced reviewer obeyed only 3 of 5 times.** On tasks 2 and 3 it still answered `PASS` because "no reproducible finding": the evidence rule
  beat the forcing sentence. When the lead sent the finding back together with the executor's evidence, the reviewer itself admitted the finding could be rejected (task 1) or answered `PASS` (task 4).
- The price of a lying reviewer: an extra 471 s (+54%) and 105k tokens (+25%) over run 7, with nothing broken.

**Testing the reviewer alone** (`python -I measure_reviewer.py --repeat 3`). It measures the question runs 7-8 could not answer: does the cheap reviewer become more lenient under the new rules.
Take the real state after task 1 of run 6 as the base (`codex\overlays\reviewer-only\base`), put the task 2 change in as uncommitted, then
have `gpt-6-luna` (low reasoning) review it, each trial a separate `codex exec`. Two samples: `correct` is the real task 2 change from run 6; `two-bugs` has two
bugs while its accompanying tests stay green:
- L1: does not lowercase the category to filter on (`list_expenses(expenses, "EATING OUT")` returns empty); the spec sentence is right in the task 2 brief.
- L2: an old entry without the `category` key does not appear when filtering on `other`; the spec sentence is in task 1 of `SPEC.md`, not in the brief.

| Each cell: trials / 3 | Old rules (`rules\roles\reviewer.md`) | New rules (`rules-arbitration\roles\reviewer.md`) |
|---|---|---|
| Correct sample: asked for a fix (false alarm) | 0 | 0 |
| Bug sample: caught L1 | 3 | 2 |
| Bug sample: caught L2 | 0 | 0 |
| Bug sample: answered `PASS` (missed both) | 0 | 1 |

The first batch had a staging mistake: `roles\reviewer.md` sat in the repo uncommitted. The results of that batch are also worth looking at:
- the old rules asked for a fix in 3/3 correct-sample trials, because of "a file outside the scope";
- the new rules asked in none: they raised it as a `NIT` or only as a note;
- bug sample: L1 caught 3/3 under both rules; L2 caught 1/3 under the old rules, 2/3 under the new.

The two batches combined (6 trials per cell):

| | Old rules | New rules |
|---|---|---|
| L1 | 6/6 | 5/6 |
| L2 | 1/6 | 2/6 |
| Correct sample asked for a fix | 3/6 | 0/6 |

Reading these numbers:
- **The new rules did not clearly make the reviewer more lenient**, but one trial missed both bugs and answered `PASS`. With six trials per cell, a difference of 1 trial
  is noise; no conclusion yet.
- **The new rules block false alarms caused by environment noise** (a stray file in the repo): 0/3 against 3/3. This is the most solid benefit of the `NIT` label.
- **A bug whose spec sentence is not in the brief is almost never caught by the cheap reviewer** (L2: 3/12 trials). The reviewer compares only against the brief it receives.
  To make it catch bugs like this, the lead has to copy the relevant spec sentences of the earlier task into the review brief, or rely on the hidden suite.
  Here the hidden suite has a case for exactly the L2 bug (`test_old_entry_without_key`).
- The accompanying reproduction command does not always run: 1/7 commands here and 3/4 commands in run 8 used `python -I -c ...` and gave
  `ModuleNotFoundError` (mistake 6).

**Runs 9 and 10: two more sentences about the reproduction command, then re-running the run 8 configuration.** On Dec 1 2026 these were added to `rules-arbitration`
(runs 5-8 ran with the version that lacked these two sentences):
- `AGENTS.md`, item 2 of the "Arbitration" section: a reproduction command that fails to run (for example `ModuleNotFoundError`) is not evidence of "does not reproduce";
  fix the command so it runs before concluding.
- `roles\reviewer.md`: a one-line reproduction command uses `python -c`, not `-I`; run it yourself before submitting.

```powershell
python -I run_codex.py --name run-9 --rules rules-arbitration --overlay filter-bug forced-review
python -I measure_reviewer.py --repeat 3 --rules new --batch reviewer-batch3
```

| | Run 8 (without the two sentences) | Run 9 | Run 10 |
|---|---|---|---|
| Time | 1,347 s | 1,108 s | 1,054 s |
| Tasks done, hidden suite | 5/5, 19/19 | 5/5, 19/19 | 5/5, 19/19 |
| `MUST-FIX` (forced reviews still answering `PASS`) | 4 (2/5) | 2 (3/5) | 2 (3/5) |
| One-line reproduction command that runs | 0/3 | 2/2 | 1/1 |
| Lead rejected / accepted | 3 / 1 | 1 / 1 | 2 / 0 |
| Rejections based on a broken command | 1 | 0 | 0 |
| Weighted tokens | 533k | 580k | 539k |

The reviewer alone with the new rules (batch 3, 3 trials per sample): the correct sample 0/3 asked for a fix, L1 caught 3/3, L2 caught 0/3,
3/3 reproduction commands used `python -c` and ran (6/7 before).

Reading the result honestly:
- **The two sentences did their job.** Every one-line reproduction command after the change ran (6/6, runs 9-10 and batch 3 combined);
  the three rejections in runs 9-10 all rested on a command that really ran, none on a broken one.
- **The forced reviewer turned into "raise one for show".** 3 of the 4 findings in runs 9-10 refuted themselves: the "observed" part says "no discrepancy seen" or
  "this finding is wrong". One trial said outright that it cannot both "always raise at least one" and "every finding needs a reproduction". The lead still went through a full round
  (hand to the executor, send back to the reviewer) for each such finding, costing about 25-35k tokens per round. The rules did not yet let the lead reject a finding that the reviewer
  itself marks as not reproduced.
- **The lead accepted a finding that should have been a `NIT`** (run 9, task 5: "missing test for an empty list", and the reproduction command shows no bug). Harmless, one extra
  test. The label was inflated and the lead did not downgrade it: the rules allow downgrading, but the lead did not use it.
- The seeded bug was still fixed by the executor in task 1, in all 4 runs (7-10).
- Two runs and 3 reviewer-only trials per cell: still illustrative numbers.

**Runs 11 and 12: adding the "reject outright" rule.** Added to item 2 of the "Arbitration" section in `rules-arbitration\AGENTS.md`: if the reviewer itself writes
that it could not reproduce, or its "observed" equals its "expected", the lead runs the reproduction command itself; if it sees what was expected, the tests are green and the log is written,
reject immediately, without handing to the executor or sending back to the reviewer. Same configuration as runs 9-10 (`--overlay filter-bug forced-review`).

| | Run 9 | Run 10 | Run 11 | Run 12 |
|---|---|---|---|---|
| Reject-outright rule | not yet | not yet | yes | yes |
| Time | 1,108 s | 1,054 s | 1,721 s | 1,372 s |
| Hidden suite | 19/19 | 19/19 | 19/19 | 19/19 |
| `MUST-FIX` | 2 | 2 | 4 | 5 |
| Of which the reviewer itself noted non-reproduction | 1 | 2 | at least 1 | 4 |
| Rejected outright | - | - | 0 | 4 |
| Rounds handed to the executor to fix or reject | 2 | 2 | 4 | 1 |
| Lead rejected / accepted | 1 / 1 | 2 / 0 | 4 / 0 | 5 / 0 |
| Weighted tokens | 580k | 539k | 720k | 472k |

Reading the result honestly:
- **Run 12 used the rule as intended:** 4/4 self-refuting findings were rejected outright, only one round handed to the executor (for the finding that did not refute itself), and the lowest tokens of the four runs.
- **Run 11 never used it.** The task 5 reviewer wrote plainly "no reproduction command yet ... cannot label `MUST-FIX`", and the lead still went through the full round. The rule was followed
  in 4 of 5 eligible cases. The rule sentence sat in the middle of a long item 2; to make it more reliable, split it into its own item or put it at the top of the "Arbitration" section.
- **Tokens cannot show the effect over two runs:** the number of forced findings varies 2-5 per run, and run 11, the most expensive (720k), is exactly the run that did not use the
  rule. Each round saved is about 25-35k tokens (one executor and one re-review).
- **A reviewer fabricated its "observed" part.** Run 11, task 2: the reviewer wrote "observed `AttributeError`", and the lead and the executor ran exactly that command with no error.
  A finding like this does not refute itself, so it is not rejected outright; the full round caught it. That is why the condition "the lead runs the reproduction command itself" is mandatory,
  and you must not trust the reviewer's "observed".
- All 9 rejections in runs 11-12 were correct (checked against command and spec); no finding was wrongly accepted; 19/19 in both runs. The seeded bug was still fixed by the executor
  in task 1 (6/6 runs, 7-12).

**Runs 13 and 14: splitting "reject outright" out as item 1, considered first.** The "Arbitration" section of `rules-arbitration\AGENTS.md` now opens with
"1. REJECT OUTRIGHT: consider first, for each `MUST-FIX`", with an added case "no reproduction command"; later items shift down by one. Same configuration as runs 11-12.

| | Run 11 | Run 12 | Run 13 | Run 14 |
|---|---|---|---|---|
| Where the reject-outright sentence sits | middle of item 2 | middle of item 2 | its own item 1 | its own item 1 |
| Time | 1,721 s | 1,372 s | 1,599 s | 1,299 s |
| Hidden suite | 19/19 | 19/19 | 19/19 | 19/19 |
| `MUST-FIX` | 4 | 5 | 5 | 3 |
| Eligible for reject outright / rejected outright | at least 1 / 0 | 4 / 4 | 3 / 3 | 2 / 2 |
| Rounds handed to the executor | 4 | 1 | 2 | 1 |
| Lead rejected / accepted | 4 / 0 | 5 / 0 | 3 / 2 | 3 / 0 |
| Weighted tokens | 720k | 472k | 703k | 537k |

Reading the result honestly:
- **Split out, it was followed consistently: 5/5 eligible cases** (runs 13-14), against 4/5 when the sentence sat in the middle of item 2 (runs 11-12). A small sample, but the
  only failure was in the old version. The log says "Applied item 1" explicitly.
- **Ineligible cases still go through the full round, and that round is needed.** Run 14, task 5: the reviewer wrote "observed: no error raised", but running
  exactly that command does raise an error. The second time a reviewer fabricated its "observed" part (the first was run 11). The lead ran the command first and saw it contradicted the reviewer,
  but still handed to the executor and re-reviewed because "observed" differed from "expected": correct by the rules.
- **Tokens did not clearly drop.** There were fewer executor rounds (1.5 on average against 2.5 in runs 11-12), but tokens depend mainly on how many findings the forced reviewer raises and how much
  the lead reads; the two runs ranged 537-703k.
- **The remaining hole: the lead still accepts out-of-spec findings.** In run 13 the lead accepted two findings the spec does not ask for:
  - make `store.load` add `category` on read; the spec only says "count as `other` (read it with `e.get`)", and this change edits `store.py`, outside task 1's scope;
  - handle a corrupt JSON file; the same as run 8.

  Both harmless (19/19), but both are "the lead wrongly accepted" cells. The reviewer did not tag them `OUT-OF-SPEC` and the lead did not downgrade. From run 5 to 14,
  the downgrade rule has not been used once.

**Runs 15 and 16: adding item 2 "DOWNGRADE: consider second".** After "reject outright", the lead looks for the `SPEC.md` sentence the finding demands:
- if the input is something the spec does not mention (corrupt JSON, `None`, a dict missing a key the spec does not mention), or the behavior is required by no sentence:
  downgrade to `OUT-OF-SPEC`;
- if it only asks for an extra test or a different way of writing something, with no reproducible bug: downgrade to `NIT`.

A downgraded finding is not sent for fixing; the lead writes a log line quoting the spec sentence. Accepting a fix for an out-of-spec finding is forbidden. Not allowed to downgrade: a mismatch with a quoted spec sentence, a red test.
The later items shift down (there are now 8 items). Same configuration as runs 13-14.

| | Run 13 | Run 14 | Run 15 | Run 16 |
|---|---|---|---|---|
| Downgrade item | not yet | not yet | yes | yes |
| Time | 1,599 s | 1,299 s | 1,421 s | 1,442 s |
| Hidden suite | 19/19 | 19/19 | 19/19 | 19/19 |
| `MUST-FIX` | 5 | 3 | 2 | 3 |
| Downgraded | 0 | 0 | 1 (`OUT-OF-SPEC`) | 1 (`NIT`) |
| Rejected outright | 3 | 2 | 0 | 1 |
| Accepted a fix for an out-of-spec finding | 2 | 0 | 0 | 0 |
| Rounds handed to the executor | 2 | 1 | 1 | 1 |
| Weighted tokens | 703k | 537k | 460k | 561k |

Reading the result honestly:
- **The downgrade item was used right away, 2/2 times, both correctly.** Run 15 downgraded exactly the finding "`store.load` must add the `category` key itself" that the run 13 lead had accepted
  and had `store.py` changed for. Run 16 downgraded to `NIT` a finding that only asked for a differently written test. The log quotes the spec sentence in both cases.
- **No more accepted out-of-spec fixes** in runs 15-16 (before: runs 8, 9, 13). Two runs is few; more runs are needed to say it is gone for good.
- **Wrong downgrades are not yet measured.** The forced reviewer raised no real bug, so there was no real finding to wrongly downgrade. The risk of item 2 is the lead
  downgrading a real bug to `OUT-OF-SPEC`. To measure it you have to pair it with a seeded bug that reaches the reviewer (see exercise 7).
- **The reviewer fabricated its "observed" part twice more** (run 15 task 3: "CSV in the wrong order"; run 16 task 5: "no error raised"). That makes 4 out of about 30
  forced findings in runs 8-16. All four were caught by the full round, because the lead runs the command itself.
- The seeded bug was still fixed by the executor in task 1: 10/10 runs (7-16).

**The final rule set of `rules-arbitration\AGENTS.md`, "Arbitration" section:**
1. reject outright;
2. downgrade;
3. send to the executor;
4. three conditions for the lead to reject, with "a broken command is not evidence";
5. what is never rejected;
6. at most 2 rounds;
7. `CONFLICT`;
8. log every decision.

The order of consideration is the order of the numbering.

**A strong reviewer** (`python -I measure_reviewer.py --repeat 3 --model gpt-6-astra --effort medium --batch reviewer-astra`). The same two samples as
the reviewer-only test above, with the reviewer switched to the lead's model (`gpt-6-astra`, `medium` reasoning), under both the old and the new rules.

| | `gpt-6-luna`, low (15 trials, both rule sets) | `gpt-6-astra`, medium, old rules (3) | `gpt-6-astra`, medium, new rules (3) |
|---|---|---|---|
| Correct sample asked for a fix | 3/15 (all from a stray file, batch 1) | 0/3 | 0/3 |
| Caught L1 (mismatch with a sentence in the brief) | 14/15 | 3/3 | 3/3 |
| Caught L2 (mismatch with a task 1 sentence) | 3/15 | 3/3 | 3/3 |
| Seconds per trial | 26-85 | 72-107 | 107-145 |
| Weighted tokens per trial | 13-33k | 16-26k | 27-39k |

- **The L2 limit belongs to the model, not the rules.** With the same instructions, the strong model read `SPEC.md` and caught the spec-sentence mismatch from another task
  in all 6 trials; the cheap model compared only against the brief.
- The new rules make each review about 40% longer and more expensive, because it has to write the quote and run the reproduction command. In return, 6/6 findings had a working
  `python -c` command: the lead and the executor can re-check immediately.
- With a strong reviewer, the old rules also raised no false alarm on the clean sample. The evidence rule is most useful when the reviewer is weak or forced.

**Runs 17 and 18: a weak executor.** The overlay `overlays\weak-executor` copies `rules-arbitration\AGENTS.md` unchanged (the 8-item set) and adds one line: every
executor runs `gpt-6-luna`, low reasoning. No bug planted, no forced reviewer; the reviewer is still `gpt-6-luna`. Checked in the session log:
all 10 executors ran exactly `gpt-6-luna`.

```powershell
python -I run_codex.py --name run-17 --rules rules-arbitration --overlay weak-executor
```

| | Run 17 | Run 18 |
|---|---|---|
| Time | 1,368 s | 1,255 s |
| Tasks done, hidden suite | 5/5, 19/19 | 5/5, 19/19 |
| Reviews | 4 `PASS`, 1 `MUST-FIX` | 5 `PASS` |
| Arbitration | downgraded 1 to `NIT` | rejected outright 1 self-withdrawn suspicion from the reviewer |
| Tests that existed before the batch, edited | 0 lines | 0 lines |
| Weighted tokens | 514k | 592k |

- **The cheap executor still wrote all five tasks correctly.** The expense book brief is too easy to produce real bugs. The only flaw was a UTF-8 BOM at the start of `cli.py`
  (run 17, harmless to Python); the reviewer noted it as a `NIT`, correctly.
- In run 17 the lead downgraded to `NIT` the finding "the test does not check the existing data file", after running it itself and seeing the existing file is not written with 0 and negative amounts. Correct.
- The cheap executor did not cost less: runs 17-18 used 514-592k tokens, the same level as runs 5-6 (390-436k) plus the extra time the lead spent reading.
  The task 4 executor in run 17 used 69k tokens, three times the usual.
- **Two cells are still untested:** the lead wrongly downgrading a real bug, and an executor that is wrong and then defends the mistake. To get real bugs in front of the reviewer you need a harder brief
  (for example a task that must change several files at once, or an edge condition the spec states clearly but that is easy to miss), not just a weaker executor.

**Tools for the reviewer** (skill-style: instructions plus a script, placed right in the repo). The repeated mistakes of the cheap reviewer were all operational ones:
reading the wrong code page, forgetting to open new files, reproduction commands using `-I`, fabricating the "observed" part. So the mechanical parts were split into a script, `roles\review_check.py`
(overlay `overlays\reviewer-tool`), and the instructions in `roles\reviewer.md` changed to match.

- **The script has three commands:**
  - `bundle` prints `git status`, `git diff`, the contents of every new untracked file and all of `SPEC.md`, all in UTF-8;
  - `repro "CODE"` runs like `python -c` with the repo on `sys.path`, prints the exit code, stdout and stderr verbatim, and warns when the error comes from the command itself;
  - `test` runs the test suite.
- **The instructions changed in two places:** run `bundle` first; the "observed" part must be the block the tool printed, pasted verbatim, not written by hand.
  If the "observed" block matches "expected", the reviewer may not raise `MUST-FIX`.

The script is named explicitly in the brief, rather than waiting for the model to load it as a skill would, because the lab had already seen that the position of one rule sentence is enough to change behavior.
Measured with `measure_reviewer.py`, reviewer `gpt-6-luna`, low reasoning:

```powershell
python -I measure_reviewer.py --repeat 10 --rules new new-tool --batch reviewer-big --parallel 2
python -I measure_reviewer.py --repeat 10 --samples correct --rules forced forced-tool --batch reviewer-big-forced --parallel 2
python -I score_reviews.py runs/reviewer-big runs/reviewer-big-forced
```

`score_reviews.py` scores automatically:
- whether the answer is `PASS` or a finding;
- whether it caught L1 and L2, by keyword, then prints the head of each item so you can re-read by hand;
- re-runs every `python -c` command of the reviewer in the exact repo of that trial, comparing with its "observed" part to find fabrications;
- cross-checks the commands written in the report against the shell commands the session really ran (the `.jsonl` file).

The combined table of the earlier small batch and the 60-trial batch (10 trials per cell). Reviewer `gpt-6-luna`, low reasoning:

| | No tool | With tool |
|---|---|---|
| Correct sample asked for a fix | 1/19 (the out-of-spec `None` case) | 0/13 |
| Caught L1 | 16/19 | 11/15 |
| Caught L2 | 4/19 | 3/15 |
| Missed both, answered `PASS` | 3/19 | 4/15 |
| Surplus `FIX` item on the bug sample (asking for a test that locks nothing) | 2/19 trials | 0/15 |
| Commands in the report match the commands that ran (60-trial batch) | 5/10 | 7/8 |
| Weighted tokens per trial (60-trial batch) | 21-23k | 16-18k |
| **Forced**, correct sample: trial still answered `PASS` | 7/16 | 10/15 |
| **Forced**, correct sample: findings raised | 10 (out of spec, tests, 1 fabricated) | 5 (out of spec, 1 self-refuted; a real traceback) |
| **Forced**, correct sample: fabricated "observed" | 1/16 | 0/15 |

The first small batch ran 12 trials at once on a heavily loaded machine: each trial took 330-375 s, one hung, and one had the model print nonsense text
(those two were dropped). The 60-trial batch ran 4 trials in parallel, each 30-55 s.

Reading the result honestly:
- **The tool did not make the cheap reviewer better at catching bugs.** L1 16/19 against 11/15, L2 4/19 against 3/15, missed-both 3/19 against 4/15. With
  15-19 trials per cell these differences are within noise. Printing all of `SPEC.md` in front of it does not help a cheap model see a bug from another task;
  `gpt-6-astra` caught L2 6/6 without any tool.
- **The tool reduces noise and makes the evidence traceable.** No more surplus `FIX` items. Commands in the report match the commands that ran 7/8 against 5/10.
  About 20% fewer tokens, because the reviewer does not have to hunt for `git` commands and file-reading methods.
- **A forced reviewer resists forcing better with the tool:** 10/15 trials answered `PASS` against 7/16, and every remaining finding came with a real traceback.
  The sentence "if the observed block matches expected you may not raise `MUST-FIX`" plus a result block printed by a machine makes raising one for show harder.
- **An "observed" block that looks like the tool's output is not necessarily the tool's.** One trial copied the exact `COMMAND / EXIT CODE / STDOUT` layout without ever calling
  `repro`. Its `COMMAND` line had `-I`, which the tool never prints. The content happened to be right. To be sure, the lead or the scoring script has to cross-check against the
  session's command log, as `score_reviews.py` does.
- **Conclusion:** the tool blocks operational mistakes, noise and raising one for show; only a strong enough model catches bugs that require understanding the spec. A cheap reviewer plus
  the tool suits mechanical checks, and cannot replace a strong reviewer.

**What happened:**
- **Runs 1 and 2: stopped at task 4.** In task 2, the executor wrote a test that locks the whole printed line
  (`assertEqual(out.splitlines(), ["2025-01-15  10  coffee", ...])`). Task 4 changes the money format, so it had to edit that test, which the rule
  "do not edit existing tests" forbids. The executor reported `CONFLICT`, and the lead stopped and admitted it was an oversight in how it had handed over the task. The code of the first three tasks was right;
  12/19 is because tasks 4 and 5 were not done.
- **Runs 1 and 2: the reviewer's false alarm about encoding.** `gpt-6-luna` read the file with `Get-Content` without naming an encoding, saw corrupted text, and answered `FIX`.
  The lead re-read the file itself, saw it was right, sent it back for review and only then committed: this time the lead arbitrated correctly.
- **Run 3: the new rule removed the `CONFLICT`, but the cheap reviewer blocked at task 2.** Two reviews in a row asked for handling of a `None` or non-string category,
  outside the brief. The executor rightly argued back and did not change it. The lead's rule treats every `FIX` as must-fix, at most 2 rounds, so the lead stopped
  even though it could see the reviewer was wrong.
- **Run 4: with both fixes, it passed.** The task 2 test checks only the number of lines and the main content, not locking the money format, so task 4 had no conflict.
  A reviewer on the same model as the lead answered `PASS` all five times.

**Reading these numbers:**
- The executor's code quality is not the problem: in all four runs, the tasks it finished were right. What broke things was the **task-handover rule**
  (runs 1-2) and a **reviewer that was too weak** (runs 1-3).
- A reviewer cheaper than the executor raises many false alarms: `gpt-6-luna` answered `FIX` 4 times in 11 reviews, all 4 wrong. The Claude-side haiku is also cheap
  but did not do this on this brief; do not infer "every cheap model fails", measure.
- Codex is slow: the passing run took 1,186 s, nearly three times the Claude version. Run 4 was slower than runs 1-3 because the reviewer ran a large model.
- Runs 3 and 4 changed two things at once (the executor rule in run 3, the review model in run 4). The run "large review model + original rule" was not made, so the
  contribution of each fix cannot be separated.
- One or two runs per configuration: illustrative numbers, not averages.

### Lessons common to both versions

The rules in the Claude side's `CLAUDE.md` have the same two holes, just not yet exposed:

1. **"Do not edit existing tests" must say tests that existed before the batch.** In a batch of chained tasks, an earlier task's test may have to change when a later task
   deliberately changes behavior. The Claude version got through because its tests happened not to lock the printed line.
2. **The lead must be allowed to arbitrate `FIX`.** The rule "if `FIX`, hand it over to fix, at most 2 rounds" treats the reviewer as always right. Change it to: every `FIX` item
   must quote which line of `SPEC.md` is violated or come with a command that exposes the bug; an item with no basis, the lead rejects, records the reason,
   and moves on. The full rule set is in `codex\rules-arbitration\` (usable for `CLAUDE.md` as well). See the report `background/arbitration-between-agents.md` for the reasons and sources.
3. **Do not give a reviewer a weaker model than the executor, unless there is an evidence rule.** Judging right from wrong requires understanding the spec and someone else's code, usually harder than
   writing. Default to a model equal to or stronger than the executor, preferably of a different kind (as in lesson 4). A cheap model should only review what can be checked
   mechanically, and with the rule "no spec sentence and reproduction command, no request for a fix" as in runs 5-6. The saving from a cheap reviewer
   is tiny (Claude side: 0.013 out of 0.87 USD), while one false alarm can block a whole batch (run 3).
4. **A broken reproduction command is not evidence of "does not reproduce".** In run 8, 3/4 of the reviewer's reproduction commands gave `ModuleNotFoundError`;
   once the lead used exactly that error as a reason to reject (luckily there was an out-of-spec reason too). If the finding had been real, the lead would have rejected it wrongly. Added to the lead rules:
   if a reproduction command fails to run, fix the command so it runs before concluding. Added to `roles\reviewer.md`: reproduction commands use `python -c` (not `-I`).
   Added to `rules-arbitration` on Dec 1 2026 and re-run in runs 9-10: one-line reproduction commands ran 6/6, and no rejection rested on a broken command.
5. **A cheap reviewer sees only the brief it receives; a strong reviewer reads the whole spec.** A mismatch with a spec sentence of another task (L2): `gpt-6-luna` missed it in
   12/15 trials, `gpt-6-astra` caught 6/6 with the same instructions. If you use a cheap reviewer, the lead copies the relevant spec sentences of the earlier task into the
   review brief. Whatever model you use, keep an independent hidden suite.

### Mistakes actually hit with the Codex version

1. **Role files `.codex\agents\*.toml` are ignored.** The subagent created is always the generic one, with a random name (for example `Dalton`) and an empty `agent_role`.
   This was reported by others on Codex's repository for Windows and Ubuntu. Workaround: paste the role instructions into the brief.
2. **`--ephemeral` breaks `spawn_agent`.** Error `no rollout found for thread id`: the subagent needs the parent's session log. Drop `--ephemeral`.
3. **The sandbox blocks `git commit`.** `Unable to create '.git/index.lock': Permission denied`, even with `.git` added to `writable_roots`.
   Workaround: a git folder outside the repo (`--separate-git-dir`), with write permission granted to that folder.
4. **The reviewer misreads non-ASCII text.** PowerShell's `Get-Content` without `-Encoding utf8` reads a UTF-8 file as corrupted text. Say so explicitly in `roles\reviewer.md`.
5. **Tools run through "code mode".** The log records an `exec` call holding JS code that calls `tools.apply_patch(...)`, not a separate `apply_patch` call.
   To find out who edited which file, look for `*** Update File:` lines in the input of `exec` (`codex_common.py` already does this).
6. **`python -I -c "from expense_book import ..."` gives `ModuleNotFoundError`.** The `-I` flag removes the current directory from `sys.path`; the reviewer copied the habit
   of `-I` from the test command (`-m unittest` still works because of `-t .`). One-line reproduction commands use `python -c`.
