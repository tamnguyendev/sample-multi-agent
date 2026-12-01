# Lesson 1 run log (runs 1-18)

> Reference, not a lesson. This is the full log of every Codex run of lesson 1: the setup is in [lesson 1.2](../1.2-single-session-codex.md), and the hands-on lesson built from runs 5-18 is [lesson 5](../5-arbitration-and-measuring-reviewers.md).

> The numbers in this section also come from the original Vietnamese runs (see the note in lesson 1.1, section 10 "Numbers").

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

The Claude version (lesson 1.1, section 10 "Numbers"): 449 s, 5/5, 19/19, and the haiku `reviewer` raised no false alarm at all.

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
