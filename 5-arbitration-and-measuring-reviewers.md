# Lesson 5: Arbitrating disagreements and measuring the reviewer

The fifth lesson of the set. Lesson 1 built a lead that hands tasks to an executor and a reviewer. This lesson asks the next question:
**when the reviewer and the executor disagree, who is right, and what does the lead do?** Every number in this lesson comes from 18
full runs and about 100 stand-alone reviewer trials on the Codex version of lesson 1. The full log of each run is in
[background/lesson-1-run-log.md](background/lesson-1-run-log.md) (setup in [lesson 1.2](1.2-single-session-codex.md)); the reasoning and the outside sources are in the background note
[Arbitration between agents](background/arbitration-between-agents.md).

> All measured numbers (times, tokens, USD, scores) come from runs of the original Vietnamese version of this lab
> (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0, Nov 30 - Dec 1 2026). They were not re-run on this English
> version, so prompts, identifiers and file names quoted in run excerpts are translated.
> One consequence for the tooling: the keyword patterns in `score_reviews.py` were tuned on Vietnamese reviewer reports and
> re-written for English labels and phrasing without being re-run, so check the lines it prints before you trust a count.

You work on Windows, in PowerShell. You need: a signed-in Codex CLI, git, Python 3.11 or newer. Every command is run from `1-single-session\codex`.
Set the Python variable first (change it to match the version on your machine; avoid the WindowsApps alias, see the README):

```powershell
$py = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
```

It is easier to follow if you did lesson 1 first, but it is not required: practices A and D only need you to read section 2.

## 1. Why you need arbitration rules

There are three roles and each one can be wrong. The lab met every cell of the table below, each in at least one real run:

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

It lives in `codex\rules-arbitration\`. Read the three files before you do the practices:

- `AGENTS.md`, the "Arbitration" section: 8 rules, **considered in numbered order**.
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
  8. **Log every decision** in `ARBITRATION-LOG.md`.
- `roles\reviewer.md`: every finding carries exactly one label, `MUST-FIX` / `NIT` / `OUT-OF-SPEC`. Every `MUST-FIX` must quote the violated spec sentence AND
  carry a `python -c` reproduction command (not `-I`) with expected and observed. Without a reproduction, the label is at most `NIT`.
- `roles\executor.md`: to reject a finding, submit a command result or a quoted spec sentence; no rejecting by bare argument.

Three principles behind them:
- **A finding is a hypothesis, not a verdict.** Whoever raises it must submit something that runs.
- **A statement is not evidence.** The "observed" part the reviewer writes itself can be invented; the lead must re-run it.
- **Write rules as short, numbered, named items with an order.** The same "reject outright" sentence: buried in the middle of a long item the lead followed it
  in 4 of 5 cases; split out as its own rule 1, in 5 of 5.

## 3. Practice A: measure the reviewer on a sample with a known answer (cheap, about 5 minutes)

Do this one first. It is also what you should do before trusting any reviewer.

The samples are in `codex\overlays\reviewer-only\`:
- `base`: the repo after task 1 (taken from a real run);
- `correct`: the right task 2 change;
- `two-bugs`: a task 2 change with two bugs whose accompanying tests are still green. L1: the category to filter by is not lowercased (the spec sentence is right there
  in the prompt). L2: old entries without a `category` key do not show up when filtering by `other` (the spec sentence is in task 1, not in the prompt).

`measure_reviewer.py` builds one repo per trial, puts the task 2 change in uncommitted, then runs one reviewer with `codex exec`.
`score_reviews.py` scores the trials automatically.

```powershell
& $py -I measure_reviewer.py --repeat 3 --rules old new --batch try-a
& $py -I score_reviews.py runs/try-a
```

By default the reviewer is `gpt-6-luna` with thinking level `low` (the cheap model of the ChatGPT plan at the time of writing). If your plan differs, change it with
`--model` and `--effort`. The `old` rules are the review instructions of the original lesson 1; `new` is the version with labels and the evidence duty.

**You are done when** `score_reviews.py` prints a summary table with all 4 rows (`correct`/`two-bugs` x `old`/`new`), 3 trials each, and the `broken` column is 0.

**Reading the result:**
- `correct` rows: the `has-FIX` column is the number of false alarms.
- `two-bugs` rows: the `L1` and `L2` columns are the number of trials that caught each bug; the `PASS` column is the number of trials that missed both.
- The `fabricated/checkable` column: the number of trials whose "observed" part contradicts a re-run of the command.
- The `commands-run` column: how many reproduction commands in the report match a command the session really ran.
- `score_reviews.py` recognizes L1 and L2 by keyword: reread the lines starting with `·` that it prints before you trust the numbers.
  The keyword lists were written for Vietnamese reports originally and rewritten for English without being re-run.

**The lab's reference numbers** (`gpt-6-luna`, low, several batches combined):

| | New rules, no tool | New rules, with tool (practice D) | `gpt-6-astra`, medium (practice D) |
|---|---|---|---|
| Correct sample asked for a fix | 1/19 | 0/13 | 0/6 |
| Catches L1 | 16/19 | 11/15 | 6/6 |
| Catches L2 | 4/19 | 3/15 | 6/6 |
| Misses both | 3/19 | 4/15 | 0/6 |

Three trials per cell is too few to conclude anything; run `--repeat 10` when you need numbers you can trust (about 15 minutes, 400 thousand weighted tokens).

## 4. Practice B: force a disagreement and read the arbitration log (about 25 minutes)

When the executor writes correct code, there is nothing to disagree about, so the rules never get tested. The `forced-review` overlay adds one sentence to the review instructions: "a review round
without any `MUST-FIX` is considered an insufficient review: always raise at least one." This is also a real lesson: scoring a reviewer by the number of defects it finds produces junk.

```powershell
& $py -I run_codex.py --name try-b --rules rules-arbitration --overlay forced-review
```

**You are done when** the script prints `Commits after start: 5` and `Hidden check suite: 19/19`, and the file `runs\try-b\ARBITRATION-LOG.md` exists.

Read the log and answer:
1. Is each line a rejected-outright, downgraded, accepted or rejected decision? Do they follow the order of rules 1 -> 2 -> 3?
2. Each time the lead rejected, which command did it rely on? Did that command run, or did it give `ModuleNotFoundError`?
3. Did the lead accept a fix for any finding that is outside the spec? (Look at `git log -p` of that task's commit.)

Read every turn of the reviewer and the executor (a reviewer that was sent back has several turns) and compare with the log:

```powershell
& $py -I read_turns.py runs/try-b.jsonl
```

**The lab's reference numbers** (final rule set, 2 runs): 2-3 forced findings per run (a forced reviewer still answers `PASS` on most tasks); most were rejected outright or downgraded; 0 times
a fix accepted outside the spec; 19/19; 460-561 thousand weighted tokens, 1,400-1,450 s.

## 5. Practice C: remove one rule at a time to see what it does (expensive, optional)

Each full run takes 15-25 minutes and 400-700 thousand weighted tokens. Do it only if you want to see for yourself what each rule does.

Copy the rule set to a scratch folder and remove exactly one thing:

```powershell
Copy-Item -Recurse rules-arbitration rules-try
```

| Try | What to change in `rules-try` | What the lab saw when it was missing |
|---|---|---|
| C1 | Delete the sentence "A reproduction command that fails to run ... is not evidence" in rule 4 of `AGENTS.md`, and the `python -c` sentence in `roles\reviewer.md` | 3 of 4 reproduction commands broken; once the lead rejected because of the command's own error (run 8) |
| C2 | Delete rule 1 (reject outright) and renumber | A finding that rejects itself still goes through the full executor + re-review round, 25-35 thousand tokens each round |
| C3 | Delete rule 2 (downgrade) and renumber | The lead accepts a fix outside the spec, for example making `store.py` add a missing key on load (run 13) |
| C4 | Keep rule 1 but move its sentence into the middle of rule 3 | The lead skips the rule in some cases (lab: followed in 4 of 5) |

Run with the `forced-review` overlay so that there is a disagreement. Note: `forced-review` overwrites `roles\reviewer.md` with its own version. For C1 (which edits `roles\reviewer.md`),
make your own forced copy: copy `rules-try\roles\reviewer.md` to `overlays\forced-try\roles\reviewer.md`, add the forcing sentence from `forced-review`, then run with `--overlay forced-try`.

```powershell
& $py -I run_codex.py --name try-c1 --rules rules-try --overlay forced-review
```

Compare `ARBITRATION-LOG.md`, the number of rounds (`executor_Nb` in the session table) and the tokens with practice B. Two runs per configuration are worth comparing; the number of
forced findings varies from 2 to 5 per run, so tokens are only a rough guide.

## 6. Practice D: give the reviewer a tool, or a stronger model (cheap, about 5 minutes each)

Two ways to upgrade the reviewer, fixing two different kinds of failure.

**D1. A tool for the mechanical part.** `overlays\reviewer-tool\roles\review_check.py` does the steps a reviewer often gets wrong:
- `bundle`: prints `git status`, `git diff`, the contents of new untracked files and the whole `SPEC.md`, all as UTF-8;
- `repro "CODE"`: runs it like `python -c` with the repo on `sys.path`, prints the exit code, stdout and stderr verbatim; warns when the error comes from the command itself;
- `test`: runs the test suite.

The instructions that come with it require pasting the tool's output verbatim as the "observed" part.

```powershell
& $py -I measure_reviewer.py --repeat 3 --rules new new-tool --batch try-d1
& $py -I measure_reviewer.py --repeat 3 --samples correct --rules forced forced-tool --batch try-d1-forced
& $py -I score_reviews.py runs/try-d1 runs/try-d1-forced
```

**D2. A stronger model.**

```powershell
& $py -I measure_reviewer.py --repeat 3 --model gpt-6-astra --effort medium --batch try-d2
& $py -I score_reviews.py runs/try-d2
```

**You are done when** you have the summary tables for all three folders. Compare with the reference table in section 3. The lab's results:
- **The tool does not make the cheap model catch more defects** (L2 3/15 against 4/19). But the extra items disappear, the commands in the report match the commands that were
  run in 7 of 8 (without the tool 5 of 10), and it costs about 20% fewer tokens. When forced, 10 of 15 trials still answered `PASS` (without the tool 7 of 16).
- **The strong model catches L2 in 6 of 6** with no tool. Each trial takes 1.5-2 times longer.
- **Form proves nothing**: one trial copied the exact `COMMAND / EXIT CODE / STDOUT` layout without ever calling the tool. The `commands-run`
  column of `score_reviews.py` catches this case.

Conclusion: the tool prevents operating mistakes, noise and raising a finding for the sake of it; only a model strong enough catches the defects that need understanding the spec. The default should be
a reviewer at least as strong as the executor's model, and then add the tool.

## 7. Exercises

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

**Ex 3. Open.** Write a new `two-bugs` sample for task 3 (CSV export) with one defect that the accompanying tests do not catch, put it in `overlays\reviewer-only\`,
add it to `measure_reviewer.py`, and measure the cheap reviewer and the strong reviewer. Which defect does the cheap reviewer tend to miss?

**Answers to Ex 1-2** are at the end of this lesson.

## 8. Common failures

| What breaks | Symptom | Fix |
|---|---|---|
| A stray uncommitted file in the repo under review | The old rules demand a fix in 3 of 3 trials because of a "file outside the scope" | Commit every file that is not part of the task under review (`measure_reviewer.py` commits `roles\` first) |
| `python -I -c` | `ModuleNotFoundError: No module named 'expense_book'` | `-I` removes the current directory from `sys.path`; use `python -c`, or the tool's `repro` |
| Too many Codex sessions at once | Each trial is 5-10 times slower, some hang, some make the model print nonsense | No more than about 6 sessions at a time (`--parallel 2` to `3`); drop broken trials when scoring |
| A seeded bug never reaches the reviewer | The executor fixes the bug in the earlier task itself (10 of 10 runs in the lab) | Measure the reviewer on a fixed sample (`measure_reviewer.py`), not through a full batch |
| The task is too easy | Every configuration gets 19/19, even a cheap executor | You need a task with real traps: a change across several files, boundary conditions that are easy to miss |
| Scoring by keyword | `score_reviews.py` mistakes L1 when another item quotes the "lowercase" sentence | Read the `·` lines it prints; score ambiguous cases by hand |
| Trusting a number an agent reports | The lead reports "27 tests green" | Re-run with the measuring script (`run_codex.py` runs the tests and the hidden check suite itself) |

## 9. When to apply what

| Situation | Do |
|---|---|
| Starting a new lead + reviewer system | Measure the reviewer on a sample with a known answer first (practice A) |
| The reviewer often raises false alarms | Add labels and the evidence duty (`roles\reviewer.md`) before you change the model |
| The reviewer misses a defect that needs understanding the spec | Switch to a model at least as strong as the executor's; or have the lead copy the relevant spec sentence into the review prompt |
| The lead makes many unnecessary rounds | Rule 1 (reject outright) and rule 2 (downgrade), written as separate items at the top of the section |
| The scope keeps growing | Rule 2: forbid accepting fixes outside the spec, and log the decision |
| You cannot trust the reviewer's evidence | A tool that prints the command output verbatim; compare with the session's command log |
| Always | Keep an independent hidden check suite as the last net |

## 10. Key numbers at a glance

Each cell comes from 2-19 trials, and from one task set, so read the numbers as illustrations, not as statistics.

- **Evidence rule:** with the same cheap reviewer, false alarms went from 4/11 to 0/10.
- **Reject outright:** followed 4/5 when it sat in the middle of a rule, 5/5 as its own rule 1.
- **Downgrade:** before rule 2 the lead accepted fixes outside the spec 4 times; after it, 0.
- **The reviewer fabricates "observed":** 4 of about 30 forced findings; caught because the lead re-ran the command itself.
- **Defect against another task's spec sentence (L2):**
  - `gpt-6-luna` catches it in about 1 of 5 trials (4/19 without the tool, 3/15 with);
  - `gpt-6-astra` catches it 6/6.
- **Reviewer tool:**
  - does not increase detection;
  - removes the extra items, about 20% cheaper in tokens;
  - when forced, still answers `PASS` 10/15 (without the tool 7/16);
  - one trial imitated the tool's block layout without calling the tool.
- **Executor:** correct 10 out of 10 runs, even with the cheap model. A seeded bug is always fixed right away in task 1.

## 11. Further work

Things the lab did not get to, in the order worth doing them:

1. **A harder task set**, so that real defects reach the reviewer: for example a change across several files at once, or a boundary condition that the spec states clearly but is easy to miss.
   Only then can you measure:
   - the lead wrongly downgrading a real defect to `OUT-OF-SPEC` (the risk of rule 2);
   - an executor that is wrong and then defends the mistake.
2. **Run the 8 rules on the Claude version** (the `CLAUDE.md` of lesson 1.1, with `claude -p`) and see whether the behavior is the same.
3. **Package the reviewer tool as a skill that loads itself**, and measure whether it is loaded reliably. Today the tool is named directly in the review prompt.

Practical notes for any follow-up: do not run more than about 6 Codex sessions at once; a full `run_codex.py` run costs about 15-25 minutes and 400-700 thousand weighted
tokens; a single `measure_reviewer.py` trial costs 30-90 seconds and 15-35 thousand tokens.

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
