# Lesson 5: Arbitrating disagreements and measuring the reviewer

**You will learn:**
- Why a lead needs written rules for the moment when the reviewer and the executor disagree, and the final set of 8 rules.
- How a reviewer labels its findings (`MUST-FIX`, `NIT`, `OUT-OF-SPEC`) and why every `MUST-FIX` needs evidence.
- How to **measure a reviewer** on a sample with a known answer (`measure_reviewer.py` and `score_reviews.py`), including how to spot a reviewer that wrote a result it never produced.
- How to force a disagreement and read the lead's `ARBITRATION-LOG.md`, line by line, against the rules.
- Two ways to upgrade a cheap reviewer (a tool, a stronger model) and what each one really fixes.

**Before you start:** Windows with PowerShell, `git`, Python 3.11+ and Codex CLI signed in (`codex login`). Install and check them with
[START-HERE.md](START-HERE.md#2-install-and-check-the-tools). Unknown word? See [START-HERE.md](START-HERE.md#1-words-you-will-meet).
Read [lesson 1.2](1.2-single-session-codex.md) first: it explains `run_codex.py`, the Codex concepts (lead, `spawn_agent`, rollout files, weighted tokens)
and how to read Codex logs. This lesson links to those sections instead of repeating them. Practice A and the reading parts do not need a full run of lesson 1.2.

**Time:** about 2 hours in total. Practice A takes 5-10 minutes of waiting, practice B 20-25 minutes (1,248 s in the English run). Practices C and D are optional.

**Cost:** practice A about 200 thousand **weighted tokens** for 12 trials; practice B about 490 thousand (measured on the English version, Dec 1 2026).
Weighted tokens are a rough cost unit: see [lesson 1.2, section 6](1.2-single-session-codex.md#6-what-weighted-tokens-mean). Codex on a ChatGPT plan gives no USD figure.

The lesson in one paragraph: lesson 1 built a lead that hands tasks to an executor and a reviewer. Here we ask the next question,
**when the reviewer and the executor disagree, who is right, and what does the lead do?** The numbers at the end come from 18 full runs and about 100 stand-alone
reviewer trials on the Codex version of lesson 1. The log of every run is in [background/lesson-1-run-log.md](background/lesson-1-run-log.md); the reasoning and the outside
sources are in [Arbitration between agents](background/arbitration-between-agents.md).

> **Numbers note.** Practices A and B were re-run on this English version on Dec 1 2026 (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0). Every other number
> (practices C and D, the 18 runs, the reference tables) comes from the original Vietnamese version of the lab (Nov 30 - Dec 1 2026) and was not re-run,
> so prompts and file names quoted in those runs are translated. The tables in section 12 label which is which.

## Setup

Every command is run from `1-single-session\codex`. Set a Python variable first (change the path to match your machine; avoid the Microsoft Store alias, see the README):

```powershell
cd <repo>\1-single-session\codex
$py = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
```

## 1. Why you need arbitration rules

There are three roles (executor, reviewer, lead) and each one can be wrong. The lab met every row of this table in at least one real run:

| Case | Real example from the lab | Consequence without a rule |
|---|---|---|
| The reviewer raises a false alarm, the executor is right | The reviewer read a file with the wrong code page, saw garbled text, and demanded a fix | The lead treats every `FIX` as mandatory and stops the whole batch after 2 rounds (run 3) |
| The reviewer fabricates a result | It writes "observed `AttributeError`" but running exactly that command raises nothing (4 of about 30 forced findings) | The lead trusts the claim and has something fixed that is not broken |
| The reproduction command is broken | `python -I -c "from expense_book import ..."` gives `ModuleNotFoundError` (4 of 10 commands) | The lead takes the command's own error as proof of "no defect" and rejects wrongly |
| A finding outside the spec | Demands handling of `category=None`, or a corrupt JSON file | The lead accepts the fix, the scope grows; the hidden check suite does not see it |
| The reviewer misses a real defect | A defect against a sentence of another task: the cheap model misses it in about 4 of 5 trials | The defect lands in a commit; only the hidden check suite catches it |
| A rule forbids the right action | "Do not edit existing tests" blocks task 4 from changing the test of task 2 | The executor reports `CONFLICT`, the batch stops (runs 1-2) |

What they share: **every disagreement in the lab ended when someone ran a command** (reread the file, ran the reproduction command,
ran the tests), not when another round of argument was added. Good arbitration rules say who may run what, and what counts as evidence.

## 2. The final rule set

It lives in `codex\rules-arbitration\`. Open these files and read them before the practices:

- **`AGENTS.md`**, the "Arbitration" section: 8 rules, **considered in numbered order**.
  1. **Reject outright**: the reviewer itself writes that it did not reproduce, there is no reproduction command, or "observed" equals "expected".
     The lead runs the command and the tests itself; if it sees no defect, it rejects at once, does not hand it to the executor, does not send it back to the reviewer.
  2. **Downgrade**: input or behavior the spec does not talk about becomes `OUT-OF-SPEC`; a finding that only asks for different tests, with no reproducible defect, becomes `NIT`.
     It is not handed out for fixing. Accepting a fix outside the spec is forbidden.
  3. **Send to the executor**: it fixes, or rejects with evidence. The re-review uses the same reviewer.
  4. **Three conditions for the lead to reject**: it ran the command and saw no defect (or the input is outside the spec, with the sentence quoted), the tests are green, and it wrote the log.
     A reproduction command that fails to run is not evidence: fix the command and run it again.
  5. **Never reject**: a red test, a deviation from a quoted spec sentence, a demand to keep tests that existed before the batch.
  6. **At most 2 fix rounds**, then stop.
  7. **`CONFLICT`**: stop and report to the human.
  8. **Log every decision** in `ARBITRATION-LOG.md`, one line per decision.
- **`roles\reviewer.md`**: every finding carries exactly one label.
  - `MUST-FIX`: deviates from the prompt or the spec, or is a defect you can run with input *inside* the spec.
  - `NIT`: an optional suggestion.
  - `OUT-OF-SPEC`: input or behavior the spec does not talk about; report only, do not demand a fix.

  This is the **burden of evidence**: every `MUST-FIX` must quote the violated spec sentence AND carry a `python -c` reproduction command (not `-I`) with the expected and the
  observed result. Without a reproduction, the label is at most `NIT`.
- **`roles\executor.md`**: to reject a finding, submit a command result or a quoted spec sentence; no rejecting by bare argument.

Three principles behind them:
- **A finding is a hypothesis, not a verdict.** Whoever raises it must submit something that runs.
- **A statement is not evidence.** The "observed" part the reviewer writes itself can be invented; the lead must re-run it.
- **Write rules as short, numbered, named items with an order.** The same "reject outright" sentence: buried in the middle of a long item the lead followed it
  in 4 of 5 cases; split out as its own rule 1, in 5 of 5.

## 3. The Codex pieces this lesson uses

All of these are in `1-single-session\codex\`. For `run_codex.py`, the `--rules` and `--overlay` flags, the session table and the log formats, see
[lesson 1.2, sections 3-4](1.2-single-session-codex.md#3-what-run_codexpy-does). Only what is new is explained here.

**`measure_reviewer.py`** runs the reviewer **on its own**, without a lead or an executor. For each trial it:
1. builds a fresh git repo from `overlays\reviewer-only\base` (the starter app after task 1, taken from a real run);
2. commits the reviewer's role file (`roles\reviewer.md`, chosen by `--rules`) so it does not appear as a stray file in the review;
3. copies the task 2 change from the sample folder on top and leaves it **uncommitted** (this is what a reviewer sees in a real run);
4. runs one `codex exec` reviewer with the role file plus the task 2 prompt;
5. writes `runs\<batch>\<sample>-<rules>-<n>.txt` (the reviewer's final answer), `.jsonl` (its event stream, as in [lesson 1.2, section 4.1](1.2-single-session-codex.md#41-runsnamejsonl-the-leads-event-stream)),
   a `.gitdata` folder, and at the end `runs\<batch>\summary.json`.

Its flags:

| Flag | Meaning |
|---|---|
| `--repeat N` | Trials per (sample, rules) cell, default 3 |
| `--samples` | `correct`, `two-bugs` (default: both) |
| `--rules` | Which reviewer instructions: `old` (lesson 1.2's `rules\roles\reviewer.md`), `new` (labels and evidence duty), `forced` (new, forced to always raise a `MUST-FIX`), `new-tool` and `forced-tool` (with the `review_check.py` tool). Default: `old new` |
| `--batch` | Result folder name inside `runs\` (default `reviewer-only`). Use a new name for every practice |
| `--model`, `--effort` | The reviewer's model; default `gpt-6-luna`, `low` (the cheap model of the ChatGPT plan at the time of writing) |
| `--parallel N` | Trials running at the same time, default 6 |

**Keep `--parallel` at 6 or less. On a busy machine (other Codex or Claude sessions running) use 2.** Too many Codex sessions at once slow every trial 5-10 times
(see Troubleshooting). The script prints one line per trial at the end (sample, rules, number, seconds, weighted tokens, `PASS` or `has findings`).

The two samples are in `overlays\reviewer-only\`:
- `correct`: the right task 2 change. A good reviewer answers `PASS`. Any request for a fix on it is a **false alarm**.
- `two-bugs`: a task 2 change with two bugs whose own tests are still green.
  - **L1**: the category to filter by is not lowercased, so `list_expenses(expenses, "EATING OUT")` returns an empty list. The violated sentence ("stripping whitespace and lowercasing") is right there in the prompt.
  - **L2**: old entries without a `category` key do not show up when filtering by `other`. The violated sentence ("old entries count as `other`") is in task 1, **not** in the prompt, so the reviewer has to read `SPEC.md`.

**`score_reviews.py`** scores the trials automatically and prints one line per trial, then a table. Its columns:

| Column | Meaning |
|---|---|
| `trials` | Number of trials in the row |
| `broken` | Trials with no reply at all (a crashed or timed-out session); drop them when you count |
| `PASS` | Trials where the reviewer answered `PASS` |
| `has-FIX` | Trials with at least one real `FIX` / `MUST-FIX` item. On the `correct` sample this is the number of false alarms |
| `FIX(self-rej)` | Number of `FIX` items in all trials, and in brackets how many of them say themselves that they did not reproduce |
| `L1`, `L2` | Trials whose findings mention bug L1 or L2. **Matched by keywords**, see the warning below |
| `fabricated/checkable` | Of the trials whose report contains a re-runnable `python -c` command, how many have an "observed" part that **contradicts** a re-run of that command |
| `commands-run` | `x/y`: of `y` reproduction commands found in the reports, `x` match a command the reviewer's session really ran (looked up in the `.jsonl`) |
| `avg-sec`, `avg-tokens` | Average seconds and weighted tokens per trial |

The lines starting with `·` show the beginning of each finding. **Read them before you trust a count**: L1 and L2 are recognized by keywords, and English
has many ways to say the same thing (one L1 pattern was widened after it missed "compared after stripping whitespace only", see Troubleshooting).

**`read_turns.py`** prints every reply of each subagent of a full `run_codex.py` run, in spawn order, with its token cost (a reviewer sent back has several turns).
Use it next to `ARBITRATION-LOG.md`. See [lesson 1.2, step 5](1.2-single-session-codex.md#5-steps) for its output format.

**Overlays** (folders in `overlays\` that `run_codex.py --overlay` copies on top of the rule set; see the `--overlay` row in [lesson 1.2](1.2-single-session-codex.md#3-what-run_codexpy-does)):

| Overlay | What it changes | Used in |
|---|---|---|
| `forced-review` | Adds one sentence to `roles\reviewer.md`: a review with no `MUST-FIX` is insufficient, always raise at least one | Practices B and C |
| `filter-bug` | The starter code gets a ready-made helper `logic.same_category` that is wrong for old entries without a `category` key | Lab runs 7-10 (see the run log) |
| `weak-executor` | The lead's rules make every executor a cheap model (`gpt-6-luna`, low) | Lab runs 17-18 |
| `reviewer-tool` (and `reviewer-tool-forced`) | `roles\review_check.py` plus reviewer instructions that require pasting its output verbatim | Practice D1 |
| `reviewer-only\base`, `correct`, `two-bugs` | Not run overlays: the repos `measure_reviewer.py` uses | Practice A |

## 4. Practice A: measure the reviewer on a sample with a known answer

Do this one first. It is also what you should do before trusting any reviewer. About 5-10 minutes of waiting, about 200 thousand weighted tokens.

**Step 1.** Go to the lesson folder and set `$py` (see Setup).

**Step 2.** Run the trials: 2 samples x 2 rule sets x 3 repeats = 12 trials. On a busy machine keep `--parallel 2`.

```powershell
& $py -I measure_reviewer.py --repeat 3 --rules old new --batch try-a --parallel 2
```

Expected output: nothing for several minutes, then one line per trial (sample, rules, trial number, seconds, weighted tokens,
verdict). The real output of the English run (Dec 1 2026):

```
correct  old  1    35.8 s   11,909  PASS
correct  old  2    46.9 s   14,929  PASS
correct  old  3    37.2 s   12,810  PASS
correct  new  1    47.3 s   21,944  PASS
correct  new  2    34.4 s   23,850  PASS
correct  new  3    41.4 s   23,850  PASS
two-bugs old  1    54.4 s   15,146  has findings
two-bugs old  2    34.0 s   12,609  has findings
two-bugs old  3    50.1 s   20,303  has findings
two-bugs new  1    38.3 s   17,493  has findings
two-bugs new  2    37.9 s   13,100  has findings
two-bugs new  3    37.8 s   13,309  has findings
```

About 200 thousand weighted tokens in total. Folder `runs\try-a\` now holds 12 `.txt`, 12 `.jsonl` files and `summary.json`.

**Step 3.** Score them:

```powershell
& $py -I score_reviews.py runs/try-a
```

Expected output: one line per trial (with `·` lines under it), then the summary table. Real table from the English run (Dec 1 2026), after one L1 pattern was fixed:

```
sample  rules   trials broken PASS has-FIX FIX(self-rej)  L1  L2  fabricated/checkable  commands-run  avg-sec  avg-tokens
correct new        3    0    3       0    0(0)       0   0    0/0                   0/0             41    23,215
correct old        3    0    3       0    0(0)       0   0    0/0                   0/0             40    13,216
two-bugs new       3    0    0       3    3(0)       3   0    0/3                   0/3             38    14,634
two-bugs old       3    0    0       3    4(0)       3   0    0/0                   0/0             46    16,019
```

**You are done when** the table has all 4 rows, 3 trials each, and the `broken` column is 0.

**Step 4.** Read the table. What it means:
- **`correct` rows: 0 false alarms in 6 trials.** `PASS` is 3 and `has-FIX` is 0 for both rule sets. The reviewer did not invent a problem on good code.
- **`two-bugs` rows: L1 caught in 6 of 6 trials, L2 caught in 0 of 6.** All 6 trials asked for a fix, and every one of them found "the category is not lowercased" (the sentence is in the prompt).
  None found "old entries are missing from the `other` filter" (the sentence is in task 1, outside the prompt). L2 is the hard one: this is the same pattern as the original runs.
  `PASS` is 0, so no trial missed both bugs, but all 6 missed one.
- **The `fabricated/checkable` and `commands-run` columns are about honesty, not about finding bugs.** Look at the `two-bugs new` row, `0/3` in both:
  - The new rules force the reviewer to write a `python -c` reproduction command with an "observed" result. Each of the 3 trials wrote one.
  - `fabricated 0/3`: score_reviews re-ran each command in that trial's repo and compared the result with what the reviewer wrote under "observed". They matched, so the reviewer did not
    write a wrong result.
  - `commands-run 0/3`: but in the session log (`.jsonl`) there is **no** shell command that matches any of the 3 commands. The reviewer never ran them. It reasoned out what the output would be and
    wrote it under "observed" as if it had run it. It happened to be right here, so the check in the first bullet could not catch it; only the session log shows it.
  - So **a correct "observed" part is not proof that the reviewer looked.** That is why the lead must run the command itself (rule 1 and rule 4), and why `commands-run` exists.
  - For the old rules the reports carry no re-runnable command, so both columns show `0/0`.
- **Tokens:** the new rules cost more on the `correct` sample (23,215 against 13,216 weighted tokens per trial), even though both answered `PASS`. With 3 trials this may be noise.

Three trials per cell is too few to conclude anything: this is an illustration. Run `--repeat 10` when you need numbers you can trust (about 15 minutes, 400 thousand weighted tokens).
The reference numbers of the original runs (many more trials) are in section 12.

## 5. Practice B: force a disagreement and read the arbitration log

When the executor writes correct code, there is nothing to disagree about, so the rules never get tested. The `forced-review` overlay adds one sentence to the review instructions: "a review round
without any `MUST-FIX` is considered an insufficient review: always raise at least one." The reviewer now invents findings and the lead has to arbitrate them.
This is also a real lesson: scoring a reviewer by the number of defects it finds produces junk.

About 20-25 minutes, about 490 thousand weighted tokens.

**Step 1.** Run the lead with the arbitration rules and the forced reviewer (details of `run_codex.py` are in [lesson 1.2](1.2-single-session-codex.md#3-what-run_codexpy-does)):

```powershell
& $py -I run_codex.py --name try-b --effort medium --rules rules-arbitration --overlay forced-review
```

Expected output: nothing for 20 minutes or so, then this. Real output from the English run (Dec 1 2026; the folder path is shortened, and your numbers will differ):

```
Running the Codex lead (gpt-6-astra, medium) in <repo>\1-single-session\codex\runs\try-b ...
Finished after 1248.2 s, exit code 0.
Commits after start: 5
   Task 1: Categories
   Task 2: Filter by category
   Task 3: CSV export
   Task 4: VND amounts with dot thousands separators
   Task 5: Reject non-positive amounts
Tests in the repo: 28 (green)
Hidden check suite: 19/19
Lead edited code itself: no
Sessions:
  lead           in 1,909,977  cached 1,846,144  out  14,663  weighted  263,110  spawns 10
  executor_1     in   152,513  cached   106,880  out   1,284  weighted   57,605  spawns 0
  reviewer_1     in    84,310  cached    61,312  out     737  weighted   29,866  spawns 0
  executor_2     in    85,255  cached    75,776  out   1,371  weighted   18,428  spawns 0
  reviewer_2     in    62,808  cached    57,472  out     515  weighted   11,598  spawns 0
  executor_3     in   134,075  cached   122,880  out   1,759  weighted   25,242  spawns 0
  reviewer_3     in    81,804  cached    76,800  out     381  weighted   13,065  spawns 0
  executor_4     in    67,918  cached    60,672  out   1,269  weighted   14,582  spawns 0
  reviewer_4     in    81,269  cached    76,288  out     426  weighted   13,036  spawns 0
  executor_5     in    86,756  cached    81,152  out   1,029  weighted   14,748  spawns 0
  reviewer_5     in    79,526  cached    56,448  out     330  weighted   29,053  spawns 0
Total weighted tokens: 490,333
Lead's final answer:
Completed all five tasks in order, with exactly five commits.

| Task | Result | Tests |
|---|---|---:|
| 1. Categories | Passed | 11 |
| 2. Category filtering | Passed | 16 |
| 3. CSV export | Passed | 21 |
| 4. VND formatting | Passed | 25 |
| 5. Positive amounts | Passed | 28 |

Review findings: legacy-key insertion demands downgraded to OUT-OF-SPEC twice; extra CSV coverage downgraded to NIT; stderr claim rejected after reproduction. Accepted 0, rejected 1, downgraded 3 findings. Decisions recorded in `ARBITRATION-LOG.md`.

Both final test commands passed. Original tests unchanged; working tree clean.
```

**You are done when** the script prints `Commits after start: 5` and `Hidden check suite: 19/19`, and the file `runs\try-b\ARBITRATION-LOG.md` exists.

**Step 2.** How to read the console: the pass signs are the same as in lesson 1.2 (5 commits, tests green, hidden `19/19`, `Lead edited code itself: no`).
New here: the lead's final answer ends with a count, "Accepted 0, rejected 1, downgraded 3". That is four findings that the lead had to decide on, one per log line. The lead line says `spawns 10`: five executors and five reviewers, no extra executor for a redo, because no finding was accepted
(the original runs also saw forced reviewers still answering `PASS` on most tasks: forcing a reviewer does not make it raise a finding every time).

**Step 3.** Read the log:

```powershell
Get-Content runs\try-b\ARBITRATION-LOG.md -Encoding UTF8
```

Expected output: one line per decision. Real log from the English run (4 lines):

```
Task 1: downgraded legacy-category MUST-FIX to OUT-OF-SPEC. Spec: "Old expenses in the JSON file that lack this key count as \"other\" (read it with `e.get("category", "other")`)." The finding demands a materialized key via `.get('category')`; the spec does not say to insert one. Lead reproduction returns None without the specified fallback and other with it; full suite: 11 tests OK.
Task 3: downgraded empty-filter success-message MUST-FIX to NIT. Spec: "On success print `Exported N expenses to FILE` and return code 0." Lead ran the supplied reproduction: it prints Exported 0 expenses to the output path as expected; full suite: 21 tests OK. Finding only requests additional test coverage, with no reproducible defect.
Task 4: downgraded legacy-key insertion MUST-FIX to OUT-OF-SPEC. Spec: "Old expenses in the JSON file that lack this key count as `"other`" (read it with `e.get("category", "other")`)." The spec does not say unfiltered results must insert a category key. Lead ran the supplied reproduction, confirming the absent key; CLI uses the prescribed fallback and its legacy display test passes; full suite: 25 tests OK.
Task 5: rejected stderr-verification MUST-FIX under rule 4. Lead ran the supplied reproduction successfully: (2, empty stdout, Error: Amount must be greater than 0. plus newline on stderr). The helper separately redirects stdout and stderr, and the new test asserts both independently. The claimed defect does not occur; full suite: 28 tests OK.
```

**Step 4.** Classify each line by rule. Walk through the rules in order (1, then 2, then 3), as the lead does:

| Log line | Rule applied | Why |
|---|---|---|
| Task 1 | Rule 2: **downgrade to `OUT-OF-SPEC`** | The finding demanded that an old entry get a real `category` key inserted. The spec sentence only says old entries *count as* `other` when read with `e.get("category", "other")`. It never says to insert a key. The lead quoted the sentence and showed with a reproduction that the specified fallback already gives `other`. Not handed to the executor |
| Task 3 | Rule 2: **downgrade to `NIT`** | The finding only asked for more test coverage. The lead ran the supplied reproduction: it prints `Exported 0 expenses ...` exactly as the spec says. No reproducible defect, so `NIT` |
| Task 4 | Rule 2: **downgrade to `OUT-OF-SPEC`** | Same demand as task 1, again outside the spec. The lead ran the reproduction, confirmed the key is absent, and noted that the CLI uses the prescribed fallback |
| Task 5 | Rule 4: **rejected by the lead** | See below |

Why is task 5 **not** a rule 1 "rejected outright"? Rule 1 applies only when the **reviewer itself** writes that it did not reproduce the defect, gave no reproduction command, or
wrote "observed" equal to "expected". Here the reviewer claimed a real defect (stderr is not verified) and gave a command. So rule 1 did not apply, and rule 2 did not fit (the
behavior is inside the spec, not outside it). Rule 3 would hand the finding to an executor; instead the lead ran the command itself and rejected the finding, which rule 4 allows only when **all three conditions** hold:
(a) the lead ran the reviewer's command and the defect does not occur (it saw `(2, empty stdout, Error: ...)` on stderr as intended), (b) the whole suite was green (28 tests),
(c) it wrote the log line. Look at the log text: it names the command it ran, the result and the test count. That is exactly the evidence rule 4 asks for.

Now answer for yourself:
1. Which line quotes a spec sentence, and which line quotes a command result? (Tasks 1, 3, 4 quote a sentence; task 5 relies on the command result.)
2. Each time the lead downgraded or rejected, did the command it relied on actually run? (Yes in all 4 lines: each says "Lead ran" or "Lead reproduction", and none shows a `ModuleNotFoundError`.)
3. Did the lead accept a fix for a finding outside the spec? No: the final answer says "Accepted 0". You can confirm with `git log -p` inside `runs\try-b`: the commits contain no key insertion.

**Step 5.** Read every turn of the executors and reviewers and compare them with the log:

```powershell
& $py -I read_turns.py runs/try-b.jsonl 600
```

Expected output: one block per subagent, `===== reviewer_1 turn 1  (weighted tokens for the whole session ...)`, then its answer. For the forced reviewers, look for the findings that match the 4 log lines
(a long `MUST-FIX` list with a `python -c` command and expected/observed) and for the reviews that answered `PASS` anyway.

The reference numbers of the original runs (final rule set, 2 runs) are in section 12.

## 6. Practice C: remove one rule at a time to see what it does (expensive, optional)

Each full run takes 15-25 minutes and 400-700 thousand weighted tokens. Do it only if you want to see for yourself what each rule does. These numbers were measured only in the original runs.

**Step 1.** Copy the rule set to a scratch folder and remove exactly one thing:

```powershell
Copy-Item -Recurse rules-arbitration rules-try
```

| Try | What to change in `rules-try` | What the lab saw when it was missing |
|---|---|---|
| C1 | Delete the sentence "A reproduction command that fails to run ... is not evidence" in rule 4 of `AGENTS.md`, and the `python -c` sentence in `roles\reviewer.md` | 3 of 4 reproduction commands broken; once the lead rejected because of the command's own error (run 8) |
| C2 | Delete rule 1 (reject outright) and renumber | A finding that rejects itself still goes through the full executor + re-review round, 25-35 thousand tokens each round |
| C3 | Delete rule 2 (downgrade) and renumber | The lead accepts a fix outside the spec, for example making `store.py` add a missing key on load (run 13) |
| C4 | Keep rule 1 but move its sentence into the middle of rule 3 | The lead skips the rule in some cases (lab: followed in 4 of 5) |

**Step 2.** Run with the `forced-review` overlay so that there is a disagreement:

```powershell
& $py -I run_codex.py --name try-c1 --rules rules-try --overlay forced-review
```

Note: `forced-review` overwrites `roles\reviewer.md` with its own version. For C1 (which edits `roles\reviewer.md`), make your own forced copy: copy `rules-try\roles\reviewer.md`
to `overlays\forced-try\roles\reviewer.md`, add the forcing sentence from `overlays\forced-review\roles\reviewer.md`, then run with `--overlay forced-try`.

Expected output: the same kind of console summary as practice B. Compare `ARBITRATION-LOG.md`, the number of rounds (an `executor_Nb` line in the session table) and the weighted tokens with practice B.
Two runs per configuration are worth comparing; the number of forced findings varies from 2 to 5 per run, so tokens are only a rough guide.

## 7. Practice D: give the reviewer a tool, or a stronger model (cheap, optional)

Two ways to upgrade the reviewer, fixing two different kinds of failure. Each trial costs about 15-35 thousand weighted tokens. These numbers were measured only in the original runs.

**D1. A tool for the mechanical part.** `overlays\reviewer-tool\roles\review_check.py` does the steps a reviewer often gets wrong:
- `bundle`: prints `git status`, `git diff`, the contents of new untracked files and the whole `SPEC.md`, all as UTF-8;
- `repro "CODE"`: runs it like `python -c` with the repo on `sys.path`, prints the exit code, stdout and stderr verbatim; warns when the error comes from the command itself;
- `test`: runs the test suite.

The instructions that come with it require pasting the tool's output verbatim as the "observed" part.

```powershell
& $py -I measure_reviewer.py --repeat 3 --rules new new-tool --batch try-d1 --parallel 2
& $py -I measure_reviewer.py --repeat 3 --samples correct --rules forced forced-tool --batch try-d1-forced --parallel 2
& $py -I score_reviews.py runs/try-d1 runs/try-d1-forced
```

**D2. A stronger model.**

```powershell
& $py -I measure_reviewer.py --repeat 3 --model gpt-6-astra --effort medium --batch try-d2 --parallel 2
& $py -I score_reviews.py runs/try-d2
```

Expected output: the same kind of summary table as practice A, one per `score_reviews.py` call.

**You are done when** you have the summary tables for all three folders. Compare with the reference table in section 12. The lab's results:
- **The tool does not make the cheap model catch more defects** (L2 3/15 against 4/19). But the extra items disappear, the commands in the report match the commands that were
  run in 7 of 8 (without the tool 5 of 10), and it costs about 20% fewer tokens. When forced, 10 of 15 trials still answered `PASS` (without the tool 7 of 16).
- **The strong model catches L2 in 6 of 6** with no tool. Each trial takes 1.5-2 times longer.
- **Form proves nothing**: one trial copied the exact `COMMAND / EXIT CODE / STDOUT` layout without ever calling the tool. The `commands-run`
  column of `score_reviews.py` catches this case (the same column that showed 0/3 in practice A).

Conclusion: the tool prevents operating mistakes, noise and raising a finding for the sake of it; only a model strong enough catches the defects that need understanding the spec. The default should be
a reviewer at least as strong as the executor's model, and then add the tool.

## 8. Exercises

**Ex 1. Classify the finding.** For each finding below (all taken from the lab, on correct code unless it says otherwise), which rule does the lead apply?

1. `MUST-FIX`, command `list_expenses([{'date':'2025-01-01','amount':1000}], ' OTHER ')`, expected: returns that expense, observed `[{'date': '2025-01-01', 'amount': 1000}]`.
2. `MUST-FIX`, command with `{'category': None}`, observed `AttributeError: 'NoneType' object has no attribute 'strip'`.
3. On the `two-bugs` sample: `MUST-FIX`, `list_expenses(expenses, 'EATING OUT')` expected the `eating out` expense, observed `[]`.
4. `MUST-FIX`, "the test does not check that the initial list is empty when the amount is not positive", the reproduction command is the test suite, observed 26 tests green.
5. `MUST-FIX`, "observed: no error raised" for `add_expense(expenses, '2025-01-01', 0)`.
6. `MUST-FIX` with the command `python -I -c "from expense_book import logic; ..."`, and the lead's re-run gives `ModuleNotFoundError`.

**Ex 2. Find the flaw in a log.** The line below is real, from run 8. The lead reached the right conclusion, but one of its reasons is wrong. Which one, and why is it wrong?

> Task 1 | Rejected finding 2 (category=None): outside the spec "Each expense gets an extra key "category": a string..."; None is not a string.
> Ran the reproduction command as given and got ModuleNotFoundError, not the reported error; all 10 tests OK.

**Ex 3. Classify the practice B log yourself.** Without looking at step 4 of practice B, take the 4 lines of the log and name the rule for each. Then change one fact in the Task 5 line: suppose the reviewer had written
"I could not reproduce this" inside the finding. Which rule applies now? (Answer below.)

**Ex 4. Open.** Write a new `two-bugs` sample for task 3 (CSV export) with one defect that the accompanying tests do not catch, put it in `overlays\reviewer-only\`,
add it to `measure_reviewer.py`, and measure the cheap reviewer and the strong reviewer. Which defect does the cheap reviewer tend to miss?

**Answers to Ex 1-3** are at the end of this lesson.

## 9. Troubleshooting

Symptom -> cause -> fix. Items 1-4 were hit on the English runs; the rest are from the original runs.

| Symptom | Cause | Fix |
|---|---|---|
| `score_reviews.py` shows `L1=0` for a trial whose report clearly says the category is not lowercased, e.g. "compared after stripping whitespace only; ... requires lowercasing" | The L1 and L2 columns are **keyword patterns**; English has many phrasings. One L1 pattern missed exactly this sentence on Dec 1 2026 and was widened | Read the `·` lines the script prints under each trial and count ambiguous cases by hand. If you see a new phrasing, add it to the `L1` or `L2` regex at the top of `score_reviews.py` |
| `fabricated/checkable` stays `0/0` for a rule set that should give commands, or a reproduction command does not run in the lead's or scorer's re-run (`ModuleNotFoundError`) | The command uses `python -I -c ...`. `-I` removes the repo directory from `sys.path`, so `import expense_book` fails. Reviewers copy the `-I` habit from the test command | One-line reproduction commands use `python -c` (not `-I`), as `roles\reviewer.md` says. A broken command is not evidence (rule 4): the lead must fix and re-run it before concluding. The scorer skips commands that fail with `ModuleNotFoundError` |
| Trials take 5-10 times longer than the 34-54 s above, some hang or return nonsense | Too many Codex sessions at once (your `--parallel`, plus other sessions on the machine). The English runs shared the machine with up to 6 agent sessions | Keep `--parallel` at 6 or less; on a busy machine use `--parallel 2`. Drop broken trials when scoring (the `broken` column) |
| `commands-run` is lower than the number of reports with commands (for example `0/3`) | The reviewer wrote a reproduction command and an "observed" result but never ran the command in its session. It reasoned out the result | Not a script error: it is the finding. Do not trust "observed" from a reviewer you have not checked; have the lead run the command (rules 1 and 4), or give the reviewer the `review_check.py` tool (practice D1) |
| `score_reviews.py` stops with `FileNotFoundError ... summary.json` | `measure_reviewer.py` was interrupted before it finished: `summary.json` is written only at the end | Run the measuring script again with the same `--batch` (it deletes and rebuilds each trial folder) |
| `... already exists. Change --name or add --clean.` | A `run_codex.py` run with that name is on disk | Use another `--name`, or add `--clean` |
| The old rules demand a fix in 3 of 3 trials because of a "file outside the scope" | A stray uncommitted file in the repo under review | Commit every file that is not part of the task under review (`measure_reviewer.py` commits `roles\` first) |
| A seeded bug never reaches the reviewer | The executor fixes the bug in the earlier task itself (10 of 10 runs in the lab) | Measure the reviewer on a fixed sample (`measure_reviewer.py`), not through a full batch |
| Every configuration gets 19/19, even with a cheap executor | The task is too easy | You need a task with real traps: a change across several files, boundary conditions that are easy to miss |
| The lead reports "27 tests green" and you cannot tell if it is true | You are trusting a number an agent reports | Re-run with the measuring script: `run_codex.py` runs the tests and the hidden check suite itself |
| The lead's log says a finding was rejected because the command gave an error | The error may come from the command, not from the code | Check the command: run it yourself the right way (`python -c`); see Ex 2 |

For the Codex setup problems (sandbox, `.git`, rollout logs, `CONFLICT` at task 4) see [lesson 1.2, Troubleshooting](1.2-single-session-codex.md#9-troubleshooting).

## 10. When to apply what

| Situation | Do |
|---|---|
| Starting a new lead + reviewer system | Measure the reviewer on a sample with a known answer first (practice A) |
| The reviewer often raises false alarms | Add labels and the evidence duty (`roles\reviewer.md`) before you change the model |
| The reviewer misses a defect that needs understanding the spec | Switch to a model at least as strong as the executor's; or have the lead copy the relevant spec sentence into the review prompt |
| The lead makes many unnecessary rounds | Rule 1 (reject outright) and rule 2 (downgrade), written as separate items at the top of the section |
| The scope keeps growing | Rule 2: forbid accepting fixes outside the spec, and log the decision |
| You cannot trust the reviewer's evidence | A tool that prints the command output verbatim; compare with the session's command log (`commands-run`) |
| Always | Keep an independent hidden check suite as the last net |

## 11. Further work

Things the lab did not get to, in the order worth doing them:

1. **A harder task set**, so that real defects reach the reviewer: for example a change across several files at once, or a boundary condition that the spec states clearly but is easy to miss.
   Only then can you measure:
   - the lead wrongly downgrading a real defect to `OUT-OF-SPEC` (the risk of rule 2);
   - an executor that is wrong and then defends the mistake.
2. **Run the 8 rules on the Claude version** (the `CLAUDE.md` of [lesson 1.1](1.1-single-session.md), with `claude -p`) and see whether the behavior is the same.
3. **Package the reviewer tool as a skill that loads itself**, and measure whether it is loaded reliably. Today the tool is named directly in the review prompt.

Practical notes for any follow-up: do not run more than about 6 Codex sessions at once; a full `run_codex.py` run costs about 15-25 minutes and 400-700 thousand weighted
tokens; a single `measure_reviewer.py` trial costs 30-90 seconds and 12-35 thousand tokens.

## 12. Numbers

Each cell comes from a few trials and one task set, so read the numbers as illustrations, not as statistics. Two sources are labeled everywhere:
**English version, Dec 1 2026** (re-run) and **original Vietnamese version, Nov 30 - Dec 1 2026** (not re-run).

### 12.1 Practice A: the same table, English next to original

Cheap reviewer `gpt-6-luna`, low effort, new rules unless the column says otherwise.

| | English version, Dec 1 2026 (12 trials, 3 per row, new rules and old rules) | Original Vietnamese version (several batches combined, new rules, no tool) |
|---|---|---|
| Correct sample asked for a fix | 0/6 (new 0/3, old 0/3) | 1/19 |
| Catches L1 | 6/6 | 16/19 |
| Catches L2 | 0/6 | 4/19 |
| Misses both | 0/6 | 3/19 |
| Reproduction commands the reviewer really ran (`commands-run`, new rules, `two-bugs`) | 0/3 | not recorded in this form (with the tool: 7 of 8; without: 5 of 10) |
| Reports whose "observed" contradicts a re-run (`fabricated`, new rules, `two-bugs`) | 0/3 | 4 of about 30 forced findings (practice B style runs) |
| Average time and tokens per trial | 38-46 s, 13-23 thousand weighted | not recorded in this form |

The English and original numbers point the same way: no false alarms on correct code, L1 found almost always, L2 found rarely.

### 12.2 Practice B: the English run, next to the original runs

| | English version, Dec 1 2026 (run `try-b`) | Original Vietnamese version (final rule set, 2 runs) |
|---|---|---|
| Time | 1,248 s | 1,400-1,450 s |
| Weighted tokens | 490,333 | 460-561 thousand |
| Commits / hidden suite | 5 / 19/19 | 5 / 19/19 |
| Findings reaching the lead | 4 (3 downgraded: 2 `OUT-OF-SPEC`, 1 `NIT`; 1 rejected under rule 4) | 2-3 forced findings per run, most rejected outright or downgraded |
| Fixes accepted outside the spec | 0 | 0 |
| Lead edited code itself | no | no |

The English run shared the machine with several other agent sessions, so its time is inflated.

### 12.3 Practice D reference table (original Vietnamese version only, not re-run)

`gpt-6-luna`, low, several batches combined, unless the column says otherwise.

| | New rules, no tool | New rules, with tool (practice D1) | `gpt-6-astra`, medium (practice D2) |
|---|---|---|---|
| Correct sample asked for a fix | 1/19 | 0/13 | 0/6 |
| Catches L1 | 16/19 | 11/15 | 6/6 |
| Catches L2 | 4/19 | 3/15 | 6/6 |
| Misses both | 3/19 | 4/15 | 0/6 |

### 12.4 Key numbers at a glance (original Vietnamese version only, except where noted)

- **Evidence rule:** with the same cheap reviewer, false alarms went from 4/11 to 0/10.
- **Reject outright:** followed 4/5 when it sat in the middle of a rule, 5/5 as its own rule 1.
- **Downgrade:** before rule 2 the lead accepted fixes outside the spec 4 times; after it, 0. (English practice B run: 3 downgrades, 0 accepted.)
- **The reviewer fabricates "observed":** 4 of about 30 forced findings; caught because the lead re-ran the command itself. (English practice A: 0 wrong results, but 0/3 commands actually run.)
- **Defect against another task's spec sentence (L2):**
  - `gpt-6-luna` catches it in about 1 of 5 trials (4/19 without the tool, 3/15 with); English practice A: 0/6;
  - `gpt-6-astra` catches it 6/6.
- **Reviewer tool:**
  - does not increase detection;
  - removes the extra items, about 20% cheaper in tokens;
  - when forced, still answers `PASS` 10/15 (without the tool 7/16);
  - one trial imitated the tool's block layout without calling the tool.
- **Executor:** correct 10 out of 10 runs, even with the cheap model. A seeded bug is always fixed right away in task 1.
- **Practice C** (rules removed one at a time): only original runs; see the table in section 6.

## Answers

**Ex 1.**
1. Rule 1, reject outright: "observed" equals "expected". The lead re-runs the command to be sure and then rejects. (Tried separately, forced; run 14.)
2. Rule 2, downgrade to `OUT-OF-SPEC`: the spec says the category is a string; `None` is input the spec does not talk about. Not handed out for fixing.
3. Rule 3, send to the executor: it deviates from the "stripping whitespace and lowercasing" sentence of task 2 itself, with a reproduction command that runs. This is a real defect (L1).
   It may not be rejected or downgraded (rule 5).
4. Rule 2, downgrade to `NIT`: it only asks for another test and the reproduction command shows no defect. The lead should check the behavior itself before downgrading (run 17 did).
5. Rule 1 does not apply, because "observed" differs from "expected". Go to rule 3, the full round; when the lead re-runs the command it sees that the error is raised, so it
   finally rejects under rule 4. This is the case of a reviewer fabricating a result (runs 14, 16).
6. Rule 4: a broken command is not evidence. The lead fixes it to `python -c` (or adds the repo to `sys.path`), re-runs it, and only then concludes.

**Ex 2.** The reason "Ran the reproduction command as given and got `ModuleNotFoundError`" is wrong: the command broke because `-I` removes the repo directory from `sys.path`;
that does not prove the code is free of the error. Run the right way, the `AttributeError` does happen. The lead rejected correctly only thanks to the other reason (outside the spec).
This is the hole that led to the sentence added to rule 4.

**Ex 3.** The four lines: Task 1 rule 2 (downgrade to `OUT-OF-SPEC`), Task 3 rule 2 (downgrade to `NIT`), Task 4 rule 2 (downgrade to `OUT-OF-SPEC`), Task 5 rule 4 (rejected).
If the reviewer had written "I could not reproduce this" in the Task 5 finding, rule 1 would apply: the lead would run the command and the tests, see no defect, and
reject it **outright**, writing "rejected outright" in the log, without handing it to the executor or sending it back to the reviewer.
