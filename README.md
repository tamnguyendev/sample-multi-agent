# Multi-agent coding with Claude Code and Codex CLI: five hands-on lessons

A training lab for developers. Lessons 1–3 cover the three multi-agent models built into Claude Code. Lesson 4 pairs
Claude Code (writer) with Codex CLI (reviewer). Lesson 5 teaches how to arbitrate when the lead, the executor and the
reviewer disagree, and how to measure a reviewer. Each lesson does one real job with one model, picked so the job fits
the model. Every lesson ships a starter project, a hidden check suite to score the result automatically, and the
numbers measured in real runs.

**New here? Read [START-HERE.md](START-HERE.md) first:** the words the lessons use, how to install and check the tools,
which lesson to take first, and a free 5-minute first run.

## Build Lessons 1 and 2 from an empty folder

These two walkthroughs follow the macOS Terminal practice sessions. Each includes the files to write, the commands or prompts to run, the output to inspect, and a final acceptance check.

| Open the walkthrough | What you will do |
|---|---|
| [Lesson 1.1 · Build the expense book step by step](1-single-session/README.md) | Start with `git init`, build `add`, `list` and `total`, define the executor and reviewer, and give the lead a prompt for each of five tasks. Reproduce the date-validation failure, then check all 6 starter tests and 19 hidden checks. |
| [Lesson 2.1 · Build the parallel runner step by step](2-parallel-sessions/README.md) | Write three task briefs and a Python lead, create one Git worktree per worker, preview the exact prompt, inspect each commit, merge and build. Run a single-session comparison from the same starting commit and check for 83/83 on both. |

> **About the numbers.** Each lesson shows two sets of numbers, labeled. **English version:** every lesson was re-run on
> this English version on Dec 1 2026 (lesson 3 by hand, because Agent Teams are interactive only). **Original version:** the earlier runs of the original
> Vietnamese version of this lab (Nov 30 – Dec 1 2026), not re-run; their quoted excerpts use the translated names.
> Same machine for both: Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0.

| Lesson | Model | The job in the lesson | Good fit when | Poor fit when |
|---|---|---|---|---|
| [1.1](1.1-single-session.md) | **One session** acts as lead, hands tasks to an `executor` subagent and reviews with a `reviewer` subagent (clean context, haiku) | 5 small related tasks in an "expense book" CLI app | A batch of small tasks in one repo, sequential work, files that depend on each other, you want it cheap | You need it fast and the tasks are independent |
| [1.2](1.2-single-session-codex.md) | The same model with **Codex CLI**: one `codex exec` lead, subagents via `spawn_agent` | The same 5 tasks and hidden suite as 1.1 | You use Codex, or want to compare tools on one job | Read 1.1 first |
| [2.1](2.1-parallel-sessions.md) | **A script is the lead**: it starts several `claude -p` sessions in parallel, each in its own git worktree; merges branches and builds ONCE at the end | 3 independent modules (EAN-13, spelling numbers in English, business days) | Work splits cleanly by file, there is an automated check, you need speed, the repo build is heavy | Tasks touch the same code or depend on each other |
| [2.2](2.2-parallel-sessions-codex.md) | The same model with **Codex CLI**: `codex exec` sessions instead of `claude -p` | The same 3 modules and hidden check as 2.1 | You use Codex, or the per-session time is large compared with the build | Read 2.1 first |
| [3](3-agent-teams.md) | **Agent Teams**: a team lead and teammates who message each other directly | A "poll" web app: backend, frontend and tester must agree on the API contract themselves | Parts must negotiate mid-way; debugging several hypotheses; reviewing from several angles | Unattended runs (it does not run with `-p`); independent tasks or small batches |
| [4](4-claude-writes-codex-reviews.md) | **Hybrid**: a script lead, Claude Code writes, Codex CLI reviews read-only, Claude accepts/rejects and fixes | A group bill-splitting module; measure the reviewer on seeded bugs, then run the real flow | Risky changes, specs with easy-to-miss details, you want a cheap review step before merging | Small, clearly specified work with good tests: the reviewer only reports trivia |
| [5](5-arbitration-and-measuring-reviewers.md) | **Arbitration and measuring the reviewer** (uses the Codex version of lesson 1): an 8-rule set for the lead, labels and a burden of evidence for the reviewer | Measure a reviewer on samples with known answers; force disagreements; remove rules one at a time; give the reviewer a tool or a stronger model | You have an agent reviewer but do not know what it catches or how often it raises false alarms; the lead loops needlessly or accepts out-of-spec fixes | A single agent with no review step |

Suggested path: 1.1 → 2.1 → 3 → 4 → 5. Add 1.2 and 2.2 if you work with Codex.
If you are unsure which model to pick: start with lesson 1.1, measure, then scale up. Reasoning and sources:
[Choosing a multi-agent model](background/choosing-a-multi-agent-model.md). Background for lesson 5:
[Arbitrating disagreements between agents](background/arbitration-between-agents.md).

## Repository layout

```
README.md                         this page
START-HERE.md                     concepts, tool checks, learning path, first run (read first)
codex_common.py                   shared helpers for the Codex variants (run `codex exec`, read Codex session logs)
1.1-single-session.md             lesson 1.1 (Claude Code)
1.2-single-session-codex.md       lesson 1.2 (the same model with Codex CLI)
1-single-session/                 starter/, hidden-checks/, measure/, codex/ (Codex runner, rules, overlays, reviewer tools)
2.1-parallel-sessions.md          lesson 2.1 (Claude Code)
2.2-parallel-sessions-codex.md    lesson 2.2 (the same model with Codex CLI)
2-parallel-sessions/              starter/ (lead.py, build.py, tasks/), hidden-checks/, codex/
3-agent-teams.md                  lesson 3
3-agent-teams/                    starter/, hidden-checks/ (with a reference solution), run-team.ps1, count_team.py
4-claude-writes-codex-reviews.md  lesson 4
4-claude-writes-codex-reviews/    starter/, hidden-checks/, seeded-bugs/, seeded-bugs-hard/, prompts/, run.py
5-arbitration-and-measuring-reviewers.md   lesson 5 (code lives in 1-single-session/codex/)
background/                       English summaries of the two research reports behind the lab, and the full run log of lesson 1
tools/check_repo.py               pre-publish check: no non-English text, no private data, no run logs
```

Run outputs go to `runs/` folders, which are git-ignored. Python 3.11+ and git are required; lessons 1–4 need
Claude Code and/or Codex CLI signed in (no API key needed).

## Numbers from the real runs

Same machine, model sonnet, signed-in subscription plan (USD is an estimate from `total_cost_usd` or from tokens).
Each configuration ran 1–3 times, so these numbers are illustrations, not reliable averages.

### English version (re-run Dec 1 2026)

Every demo was re-run on this English version (lesson 3 by hand in a terminal), on the same Windows 11 machine, Claude Code 2.1.332,
Codex CLI 0.171.0. Several runs overlapped on the machine (up to about 6 agent sessions at once), so wall-clock times
are inflated, most visibly for Codex; tokens and scores are not affected by load.

| Lesson | Run | Time | Cost | Hidden score | Notes |
|---|---|---|---|---|---|
| 1.1 | `claude -p`, sonnet lead/executor, haiku reviewer | 257 s | 0.85 USD | 19/19 | 10 subagent calls, reviewer `PASS` 5/5, 26 tests |
| 1.2 | `run_codex.py`, gpt-6-astra medium | 1,212 s | 377 thousand weighted tokens | 19/19 | 10 spawns, reviewer `PASS` 5/5, 29 tests |
| 2.1 | parallel / single session | 60.7 s / 71.3 s (session) | 0.233 / 0.127 USD | 83/83 both | parallel 1.17x faster, 83% more expensive |
| 2.2 | parallel / single session | 186 s / 646 s (single slowed by machine load) | 56 / 35 thousand weighted tokens | 83/83 both | the lead committed for the worktree sessions (sandbox) |
| 3 | Agent Teams, started by hand with `run-team.ps1` | 297 s | about 2.03 USD (967 thousand weighted tokens) | 12/12, 0 fix rounds | 3 teammates, 22 teammate-to-teammate messages; the API contract was agreed in 14 s without the lead; the lead committed first and did not hang at shutdown (the original run hung for over 3 hours) |
| 4 | `benchmark --set hard`, Claude / Codex reviewer | 36.7 s / 112.1 s | 0.203 USD / 57 thousand tokens | seeded bugs 5/5 both | the score line counted follow-on findings under K3: read extras by hand |
| 4 | `flow`, Claude writes, Codex reviews | 392 s | 0.148 USD + 62 thousand tokens | 35/35 before and after | writer right first time; reviewer reported nothing, fix step skipped |
| 5 | practice A: 12 reviewer-only trials, gpt-6-luna low | 34–54 s per trial | about 200 thousand weighted tokens | — | correct sample: 0/6 false alarms; L1 caught 6/6; L2 caught 0/6 |
| 5 | practice B: forced reviewer, arbitration rules | 1,248 s | 490 thousand weighted tokens | 19/19 | 4 forced findings: 3 downgraded (2 `OUT-OF-SPEC`, 1 `NIT`), 1 rejected after the lead ran the reproduction, 0 accepted; every decision logged |

Bugs found and fixed while re-running: `lead.py` (lesson 2.1) did not find `claude` outside PATH; `read_stream.py`
(lesson 1.1) crashed on stream files written by PowerShell (BOM / UTF-16); one English L1 keyword pattern in
`score_reviews.py` (lesson 5) was too narrow.

### Original Vietnamese version (Nov 30 – Dec 1 2026)

| Lesson | Time | Estimated USD | Hidden score | Notes |
|---|---|---|---|---|
| 1. One session + subagents | 360–449 s | 0.76–0.87 | 19/19 both runs | 10–12 subagent calls; `reviewer` caught 1 deviation from the prompt in run 2 |
| 2. Parallel sessions, one final build | 64–91 s | 0.28–0.45 | 83/83 all 3 runs | Single-session control: 78–99 s, 0.19–0.21 USD. Parallel was only 1.04–1.21x faster and cost 45–118% more, because the tasks are small and the simulated build does not compete for CPU |
| 3. Agent Teams | 230 s of work (including ~70 s waiting for permission approvals), 1 run | ~1.98 (lead 42%) | 12/12, 0 fix rounds | 3 teammates, 19 teammate-to-teammate messages; three API proposals crossed, settled by themselves in ~15 s, the lead did not intervene. The lead then hung for over 3 hours waiting for shutdown confirmations |
| 1, Codex version | 569–1,721 s, 18 runs | 233–720 thousand weighted tokens (ChatGPT plan, no USD) | 12/19, 12/19, 8/19, **19/19** x15 | Runs 1–3 failed because of the "do not edit existing tests" rule and a cheap-model reviewer raising false alarms. Run 4 (reviewer on the lead's model) and runs 5–6 (cheap reviewer + evidence rule) passed everything with 0 false alarms. Runs 7–16 seeded bugs and forced the reviewer: the lead rejected 25, accepted 4, downgraded 2, and logged everything. The rule "the reproduction command must run" (runs 9–10) removed rejections based on broken commands; "reject outright" was followed in 4/5 cases when buried in a rule, 5/5 once it became rule 1 (runs 13–14); with "downgrade" as rule 2 (runs 15–16) no more out-of-spec fixes were accepted. Runs 17–18 gave the executor a cheap model: still all correct, the tasks are too easy to produce real bugs. Reviewer-only trials: on a spec error in another task's area, the cheap model missed 12/15 trials, the lead's model caught 6/6. Giving the cheap reviewer a mechanical check script (`roles/review_check.py`), 60 trials: no better detection (other-task bug 3/15 vs 4/19), but no more unneeded fix requests, about 20% fewer tokens, and when forced it still answered `PASS` in 10/15 trials (7/16 without the tool). Scored automatically with `score_reviews.py`. See [lesson 1.2](1.2-single-session-codex.md), [lesson 5](5-arbitration-and-measuring-reviewers.md) and the [run log](background/lesson-1-run-log.md) |
| 2, Codex version | parallel 148 s; single session 235 s | 57 and 38 thousand weighted tokens | 83/83 both | Each session is about 3x slower than Claude, so parallel was 1.59x faster. Sessions in a worktree could not commit by themselves (sandbox); the lead commits for them. See [lesson 2.2](2.2-parallel-sessions-codex.md) |
| 4. Claude writes, Codex reviews | Codex review 71–97 s; Claude review 34–43 s | Claude review 0.11–0.21; Codex on a ChatGPT plan, not converted | Seeded bugs: both caught 6/6 and 5/5, 2 runs each | One follow-on bug outside the answer key in the hard set: Codex reported it as its own finding (2/2), Claude mentioned it as a side remark inside finding K5 (2/2). Real flow: the writer was right first time, the reviewer only reported trivia |

## Tested on

Windows 11, PowerShell 5.1, Claude Code 2.1.332, Codex CLI 0.171.0 (Codex versions of lessons 1 and 2, and lesson 4),
Python 3.13, git. The Lesson 1.1 setup and acceptance commands have also been checked on macOS with Bash and Zsh. The timing and cost measurements above come from Windows. The interactive mode of lesson 1 was not tried by hand for those measurements (it was run with
`claude -p`). The English version was re-run for every lesson on Dec 1 2026: lessons 1.1, 1.2, 2.1, 2.2, 4 and 5
(practices A and B) by script, lesson 3 (Agent Teams, interactive only) by hand in a terminal.

## What we tried, what broke, how we fixed it

This is the most important part: each row is a real failure hit while running the lessons.

| Broke | Symptom | Fix |
|---|---|---|
| Child sessions read the machine's user-level `CLAUDE.md` | `claude -p` sessions and teammates followed the machine-wide rules (on the test machine: reading another tool's docs and running its commands), wasting tokens and skewing the measurements | Add `--setting-sources project` (lessons 2, 3) or `project,local` (lesson 1) so only the project's settings load |
| `python` is the WindowsApps alias | `python` opens the Microsoft Store or does not run the tests | Call Python by its full path (`$py`); the lesson 3 script puts the real Python first on PATH |
| PowerShell 5.1 mangles arguments with non-ASCII characters or quotes | The lead receives a truncated prompt and does the wrong thing | Keep the full prompt in a file (`LEAD-PROMPT.md`) and pass a short ASCII sentence telling the lead to read it |
| The Windows console cannot print non-ASCII text | `UnicodeEncodeError` in a Python script | `sys.stdout.reconfigure(encoding="utf-8")` |
| Logs written inside the repo | The lead commits the log files | Write logs outside the repo folder |
| Counting Agent Teams messages | The transcript records every SendMessage call twice with the same id, so a raw count doubles | `count_team.py` deduplicates by id |
| A `Read(./.env)` deny rule in `.claude/settings.json` | Teammates were asked to approve even read-only commands like `cd ... && cat ...`; the whole team stood waiting | Drop deny rules you do not need; pre-allow `ls`, `cat`, `cd` (lesson 3) |
| The Agent Teams lead waits forever for shutdown confirmations | All three teammates agreed to shut down, the lead only received one notification and sat "waiting for backend and tester" for over 3 hours without committing | Tell the lead to commit right away; the lead prompt says commit first, then request shutdown, and do not wait for confirmation (lesson 3) |
| Codex ignoring the user config on Windows | `--ignore-user-config` also drops the sandbox mode; Codex is "blocked by policy" and cannot read files | Pass `-c windows.sandbox=...` back in (lesson 4, `codex_common.py`) |
| Parallel sessions hang | `claude` processes left behind after the script stops | Set a timeout and kill the whole process tree by PID (`taskkill /T /F /PID`); a Job Object is sturdier still |

## Checklist before handing a lesson to someone else

- [ ] It runs from a clean clone, following the lesson step by step, with no files from outside the lesson.
- [ ] No author-specific paths (user folder, private drives) in commands for the reader.
- [ ] No API keys, tokens or passwords; no API key needed (runs on a signed-in Claude account).
- [ ] The Claude Code version and OS it was tested on are stated, and so is what was not tested.
- [ ] Each lesson has "what you should see when it passes" and a hidden check suite that scores automatically.
- [ ] The numbers table comes from real runs and states how many runs.
- [ ] Re-read every log excerpt before putting it in a lesson.

Run `python -I tools/check_repo.py` before every commit: it fails on non-English letters, private paths, emails,
session ids and raw run logs.

## Further work

1. **A harder job**, so real bugs reach the reviewer, for example a change spanning several files, or edge cases the
   spec states clearly but that are easy to miss. Only then can you measure:
   - the lead wrongly downgrading a real bug to `OUT-OF-SPEC` (the risk of rule 2);
   - an executor that gets it wrong and then defends the mistake.
2. **Run the 8-rule set on the Claude version** (lesson 1's `CLAUDE.md`, `claude -p`) and see whether it behaves the same.
3. **Package the reviewer tool as an auto-loaded skill** and measure whether it gets loaded reliably. Today the tool is
   named directly in the prompt.
4. Re-run the lessons in English and compare with the numbers above.
