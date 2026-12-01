# Tutorial 3: Agent Teams, when the parts have to agree with each other

> All measured numbers (times, tokens, USD, scores) come from runs of the original Vietnamese version of this lab
> (Windows 11, Claude Code 2.1.332, Codex CLI 0.171.0, Nov 30 - Dec 1 2026). They were not re-run on this English
> version, so prompts, identifiers and file names quoted in run excerpts are translated.
> The numbers and messages in this lesson come from one real run on Nov 30 2026 (`run-1`). One run is only an illustration.

This is the last of three lessons on using several agents in Claude Code.
You will build a team: one **lead** and three **teammates** (`backend`, `frontend`, `tester`) making a small voting app.
What makes it worth watching: the three teammates **message each other** to settle the API contract, and you can see what they say.

You need: Windows, PowerShell, Claude Code installed and signed in (this lesson was written with version 2.1.332),
Python 3 and git in PATH.
Cost: the real run cost about 2 USD (estimated) for a 4-file app (see section 8). This is the most token-hungry of the three approaches.

---

## 1. What Agent Teams are

One Claude Code session acts as the **lead**. The lead creates **teammates**. Each teammate is its own session with its own context.
The difference from subagents: teammates **message each other directly** (the `SendMessage` tool, addressed by name)
and share one **task list**. A subagent only reports its result back to whoever called it.

The feature is **experimental** and off by default. It **only works in interactive sessions**. With `claude -p` no teammates are spawned.

## 2. When to use it, when not to

Use it when the parts **have to agree on something midway**:

- Several parts plug together through a contract that does not exist yet (an API, a file format, field names). This lesson is an example.
- Debugging when the cause is unclear: each teammate follows one hypothesis, then they argue to rule some out.
- Reviewing from several angles: security, performance, test coverage. One person per angle, then compare.

Do not use it when:

- The jobs are **independent** and need no agreement: use **lesson 2** (several independent sessions).
- It is a small batch of related jobs that one session can finish: use **lesson 1** (lead + subagents in one session).
- Several jobs edit **the same file**: teammates are not isolated by worktrees, so editing a shared file makes them overwrite each other.

On cost, the lab's numbers: Agent Teams cost about **2.5 to 2.8 times** one session doing the whole batch, because each teammate
re-reads the repo on its own and the lead also reads every teammate's report. Times vary a lot between runs.
And: when the work does **not require** agreement, the lab's teammates **rarely message each other**. They do their part and report to the lead.
That is why this lesson picks a task where the three parts cannot be finished without agreeing first.

The official documentation recommends teams of 3 to 5 people, about 5 to 6 tasks each, and getting started with review or
research work (no code) first. This lesson uses small coding work because we want to see the agreement happen.

## 3. Turn the feature on

Option 1, only for the current PowerShell window (the `run-team.ps1` script already does this):

```powershell
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"
```

Option 2, permanently in `settings.json` (user-level or project-level):

```json
{
  "env": {
    "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
  }
}
```

Note: when the flag is on, a subagent that Claude **gives a name** (the `name` parameter of the `Agent` tool) runs as a teammate.
A team can appear even when you did not ask for one. To turn it off, set the value to `"0"`.

## 4. The files

Everything is already in the `3-agent-teams` folder:

```text
3-agent-teams\
  starter\               what the team sees
    SPEC.md              product requirements, does NOT fix the API
    CLAUDE.md            team rules
    LEAD-PROMPT.md       the lead's prompt
    .claude\settings.json  just enough permissions, no bypass
  hidden-checks\         the hidden acceptance check, the team must not see it
  run-team.ps1           launch script
  count_team.py          counts the numbers from the transcripts
```

Open each file in `starter` and read them once. Three main points:

- **`SPEC.md`** deliberately does **not** give API paths or the JSON shape. It only states the required behavior
  (a page at `/`, voting raises the count by exactly 1, a non-existent option gives a 4xx error, 20 concurrent votes lose no vote)
  and a **machine-readable JSON block template** so `backend` can write the contract into `API-CONTRACT.md`.
- **`CLAUDE.md`** sets the rules: the lead writes no code; each teammate edits only their own files; agree on the contract before
  writing code; tests must really run.
- **`.claude\settings.json`** allows `python`, `ls`, `cat`, `cd`, a few needed `git` commands, and denies `git push`, `pip`, `rm -rf`.
  The permission mode is `acceptEdits`. No bypass.
  The real run used an older version that also had a deny rule for `Read(./.env)` and did not yet allow `ls`, `cat`, `cd`. Two teammates
  ran `cd "..." && cat SPEC.md` and were asked for approval; they waited about 70 seconds until the person running the lab approved.
  The current version fixes this.

Why pre-grant permissions? Teammates **inherit the lead's permission mode**, and a teammate's permission prompt surfaces in the lead's session.
Without pre-granted permissions you would have to click constantly.

## 5. Run it

Open PowerShell (no tmux needed), stand in the repository root (the folder that contains `3-agent-teams`), and run exactly one line:

```powershell
powershell -ExecutionPolicy Bypass -File ".\3-agent-teams\run-team.ps1"
```

The script does this in order:

1. Creates `runs\run-1` (a copy of `starter`) inside `3-agent-teams`, runs `git init` and makes the first commit.
2. Sets `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` for this window.
3. Opens `claude` interactively with **one short ASCII sentence** telling it to read `LEAD-PROMPT.md`.

Why does the prompt live in a file instead of being passed directly? PowerShell 5.1 cuts command-line arguments at a double quote
and can corrupt accented text. The lab was bitten by this: the lead received only half a sentence and went looking for work elsewhere.
A short sentence with no accents and no quotes is safe.

To run again: add `-Name run-2` (a new name) or `-Clean` (delete the old run with the same name).
Do not run again while the previous session is still open: the script prints `... already exists` and stops. The real run hit exactly this
when the first session was waiting on the trust-folder prompt in another window.

**The trust-folder prompt.** The first time, `claude` asks whether you trust this folder (because it contains `.claude\settings.json`).
You just copied this folder from `starter`, which you read in section 4, so choose **Yes, I trust this folder**. Do not choose it blindly for an unfamiliar folder.

After that the lead reads `LEAD-PROMPT.md`, creates three teammates and creates tasks. You do not have to type anything more.

## 6. Watch the conversation live

This is the part most worth watching. By default teammates run **in-process**: everything lives in one PowerShell window.

Below the input box there is an **agent panel** listing the teammates. Keys:

| Key | Effect |
|---|---|
| Up/Down arrows | select a teammate (or the `main` row, which is the lead) |
| Enter | open that teammate's log, and type to message it directly |
| Esc | deselect; while viewing a teammate, Esc **interrupts that teammate's current turn** |
| `x` | stop the selected teammate |
| Ctrl+T | show/hide the task list |
| Shift+Tab | change the permission mode of the teammate you are viewing |

How to watch so it looks like a "meeting":

1. Right after the lead creates the team, select `backend` and press Enter. You will see it send `SendMessage` to `frontend` and `tester`
   proposing paths, a JSON shape and error codes.
2. Esc, select `frontend`, Enter: watch it reply and suggest tweaks.
3. Ctrl+T to see the tasks: once the "agree on the contract" task is done, the other three tasks open.
   In the real run the lead session had no `TaskCreate` tool, so the lead kept the task list in its own replies; Ctrl+T was empty.
4. An idle teammate's row hides after about 30 seconds when the whole team is idle. The teammate **is still running**; message it by name and the row returns.

Typing into a teammate you are viewing sends the message **to that teammate**, not to the lead. Be careful: you can disturb the contract they just agreed.
The first time, only **watch**; do not intervene.

**Split panes.** The documentation describes a mode with one pane per teammate, but it needs **tmux** or iTerm2.
tmux works best on macOS and has limits elsewhere; on Windows with PowerShell use in-process as above.
If you still want to try it in an environment with tmux: set `"teammateMode": "auto"` in `~/.claude/settings.json`
and run `claude` inside tmux. This lesson does not use it.

In the real run the lead session showed each finished teammate as a line `● Teammate @name finished` with a summary.
A screenshot of the lead session at the end showed this: the three teammates reported finished, the `frontend` row had shut down,
and the lead was still sitting on a line saying it was waiting for `backend` and `tester` (the reason is in section 9).

Note: the real run had **auto mode** on (an `auto mode on` line at the bottom of the screen), switched by Shift+Tab during the run.
This lesson does not need auto mode; keeping the `acceptEdits` mode from `settings.json` is enough.

## 7. Acceptance check

The lead does its own acceptance check following `LEAD-PROMPT.md` (run the tests, fetch the page `/`, compare against `API-CONTRACT.md`, at most 2 fix rounds).
You add three more steps. Open a **second** PowerShell window (do not type into the running session).

Step 1. The hidden check, which reads the `API-CONTRACT.md` the team agreed on. Stand in the `3-agent-teams` folder:

```powershell
python -I .\hidden-checks\hidden_check.py .\runs\run-1
```

It passes when you see `Total: 12/12 checks passed`. The check starts the real server on a free port and really votes, including 20 concurrent votes.

You can also run the check against the bundled reference solution to see what a full pass looks like:

```powershell
python -I .\hidden-checks\hidden_check.py .\hidden-checks\reference
```

Step 2. Click through it yourself in a browser:

```powershell
cd .\runs\run-1
python server.py --port 8000
```

Open `http://127.0.0.1:8000/`. Click an option: its vote count goes up by 1 without a page reload. Stop the server with Ctrl+C.

Step 3. Read `API-CONTRACT.md` and `RESULT.md`: does the contract match `server.py` and `index.html`?
(The real run had no `RESULT.md`: the lead hung before that step, and the person running it only told it to commit and stop.)

Hidden check result of the real run, run both before and after the commit (the check's codes are shown with this English version's wording):

```text
PASS  K1  all 4 files present by name
PASS  K2  standard library only
PASS  K3  API-CONTRACT.md has a json block matching the template
PASS  K4  server starts on --port, GET / returns 200
PASS  K5  GET / is index.html
PASS  K6  page contains the documented API paths and calls them with fetch/XHR
PASS  K7  listing: >= 2 options, distinct ids, all votes 0
PASS  K8  vote: 2xx, the right option +1, other options unchanged
PASS  K9  unknown option: 4xx, totals unchanged, server still running
PASS  K10 20 concurrent votes lose no vote
PASS  K11 test_e2e.py: >= 4 tests, uses urllib, starts its own server, no hard-coded port
PASS  K12 python -m unittest test_e2e is green

Total: 12/12 checks passed
```

The team got it right the first time, with no fix round. The team's own test file (`test_e2e.py`) has 10 tests, all 10 green.

## 8. Count the numbers with count_team.py

Leave the `claude` session with `/exit` (after the team is done), then, standing in the `3-agent-teams` folder:

```powershell
python -I count_team.py runs\run-1
```

The script reads the transcripts in `~\.claude\projects\<folder path, every non-alphanumeric character replaced by "-">\`:
the lead's `<session id>.jsonl` and each teammate's `<session id>\subagents\agent-a<name>-<hash>.jsonl`.
It prints:

- the number of teammates, and the time from the first to the last transcript line;
- the number of `SendMessage` messages: teammate to teammate, teammate to lead, lead to teammate;
- one line per message: `who -> who: summary`, in time order;
- tokens per person and in total, **weighted tokens** = `in + 2 x cache_write + 0.1 x cache_read + 5 x out`,
  converted to USD with the factor `2.1e-6` (sonnet). This is an **estimate**, not a bill: a subscription login has no real dollar amount;
- the files each person wrote, with a warning if the lead wrote code files (`.py .html .js .css .ts`).

Add `--json` for machine-readable output, and `--session <session id prefix>` if the folder has several sessions.
(`--project-dir <transcript folder>` points at the transcript folder directly.)

The time includes moments when the session was waiting for you (for example on a permission prompt), so treat it as an upper bound.

**Comparison.** To compare with the other two approaches, use the same task: lesson 1 (one session, subagents) and lesson 2 (several sessions)
on the same `SPEC.md`, then grade with the same `hidden_check.py`. Before that, let the other two approaches **settle the API themselves**
(one person writing both sides is not an agreement).

### Numbers from the real run

One run, sonnet model, subscription login.

| Measure | Value |
|---|---|
| Teammates | 3 |
| Messages teammate -> teammate | 19 |
| Messages teammate -> lead | 7 (4 work reports, 3 agreements to shut down) |
| Messages lead -> teammate | 3, all three shutdown requests. Apart from the prompts at creation, the lead sent no work messages to teammates |
| Working time | 3 minutes 50 seconds, from the lead reading its prompt to the lead finishing the acceptance check and asking for shutdown. About 70 seconds of that was two teammates waiting for permission approval |
| Time printed by `count_team.py` | 11,392 seconds. This figure includes more than 3 hours of the lead waiting for shutdown (section 9); it is not working time |
| Weighted tokens | 943,835, about 1.98 USD estimated. Lead 400 thousand, `backend` 205 thousand, `tester` 173 thousand, `frontend` 166 thousand |
| Lead wrote code files | No (as the rules require) |
| Hidden check | 12/12 |
| Fix rounds | 0 |

The lead used the most tokens even though it wrote no code: it reads every teammate's report and re-verifies. While waiting, the session does not call the model, so it costs nothing extra.

### How the contract was agreed

This is the part only Agent Teams has. What really happened, with times from the transcripts (UTC):

1. **12:12:21.** `frontend` sent a proposal first, to both `backend` and `tester`: `GET /api/options` returns `{"options":[...]}`,
   `POST /api/options/{id}/vote` with no body, 404 errors shaped like `{"error": ...}`. It sent early because it read `SPEC.md`
   with the `Read` tool, which did not trigger a permission prompt.
2. **12:13:31-12:13:34.** `backend` and `tester` had just been approved for permissions and sent their own proposals at the same moment.
   The three proposals crossed. `backend`'s was almost identical to `frontend`'s. `tester`'s differed in one place: the JSON root is a **bare array** `[{...}]`.
3. **12:13:34.** `frontend` messaged `backend`: "frontend AGREES with your contract (items 1-5, matches my proposal)".
4. **12:13:39.** `tester` read both proposals and dropped its own: "tester AGREES with your version ... Dropping my bare-array
   proposal." Plus a hint for the server: `request_queue_size >= 64` so 20 simultaneous connections are not refused on Windows.
5. **12:13:40-41.** Before `tester`'s message arrived, `frontend` and `backend` had both messaged `tester`, asking it to use the object shape.
   `frontend` also told `backend`: "Do not write API-CONTRACT.md before tester confirms."
6. **12:14:03.** `backend` wrote `API-CONTRACT.md` and `server.py` and told the other two. After that `frontend` wrote the page and `tester` wrote the tests.

From the moment all three could send proposals to the moment all three had agreed, only about 15 seconds passed, and the lead never intervened.
The lead only observed, noting in its own session that all three had sent proposals at once so the proposals crossed, that the messages between
them would wake each other up, and that it was leaving them to settle it.

`tester`'s `request_queue_size` hint is also worth noticing: the testing teammate thought about concurrent load and warned
the server's author before the code was written. That is the kind of exchange lessons 1 and 2 do not have.

## 9. Clean up

In the lead session, ask the lead to shut down each teammate, in plain words:

```text
Ask the backend teammate to shut down
```

(address them by their exact names `backend`, `frontend`, `tester`). The lead sends a stop request; the teammate may agree or refuse with a reason.
Shutdown is a bit slow because a teammate finishes its current turn before stopping. For an urgent stop: select the teammate in the agent panel and press `x`.

**The lead can wait for shutdown forever.** The real run hit exactly this. At 12:15:42 the lead sent shutdown requests to all three.
Each teammate's transcript shows all three agreed within 2 to 6 seconds, and the tool returned "Shutdown approved ... is now exiting".
But the lead only received the notification `frontend has shut down`. The lead ended its turn with a line saying it was waiting for `backend` and `tester`,
nothing arrived to wake it again, and it sat that way for more than 3 hours, without having committed (the screenshot in section 6).

The fix: tell the lead, in plain words, that it no longer has to wait for teammates to shut down and should commit right away. The lead committed within 8 seconds.
The current `LEAD-PROMPT.md` was changed after that run: it writes `RESULT.md` and commits **first**, only then asks for shutdown, and does not wait for confirmation.
Do not fully trust shutdown confirmations; check the agent panel or the transcripts.

Then leave the session with `/exit`. The team configuration folder (`~\.claude\teams\...`) is cleaned up when the session ends; there is no separate "delete team" command.

Check that no Python server was left behind:

```powershell
Get-Process python -ErrorAction SilentlyContinue | Select-Object Id, StartTime, Path
```

If you see a `python` process this run left behind, stop it with `Stop-Process -Id <Id>`.

The task list stays in `~\.claude\tasks\session-<first 8 characters of the session id>\` after the session ends; delete it yourself if you like.
To delete the run: `Remove-Item -Recurse -Force "...\3-agent-teams\runs\run-1"`.

## 10. Common problems

| Symptom | Usual cause | Fix |
|---|---|---|
| No teammates appear | the flag is not on; or you used `claude -p`; or the lead used ordinary subagents | check `$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`; run interactively; tell the lead: "use an agent team, create named teammates" |
| The lead writes code itself | it saw teammates being slow and did the work for them | tell the lead: "wait for the teammates to finish before continuing"; `count_team.py` will warn |
| A teammate does not answer | it got a message but has no reason to reply; or it stopped early after an error | press Enter on the teammate to read its log and message it again; or tell the lead to create a replacement |
| A task is stuck | the teammate forgot to mark it done | Ctrl+T to look; check whether the work is done; ask the lead to nudge or update the task |
| The lead says "done" when it is not | the lead ended early | tell it: "continue, not all three tasks are done" |
| Constant permission prompts | a missing `allow` rule | add it to the run's `.claude\settings.json`; the prompt appears in the lead session |
| The lead follows strange instructions | a machine-wide user-level CLAUDE.md that you load into every session | the prompt already says to ignore it; if it still strays, stop it and message it again |
| Edits overwrite each other | two teammates edit the same file | split files by owner; `CLAUDE.md` already forbids it; this is why each file has one owner |
| After `/resume` the lead calls teammates that no longer exist | `/resume` and `/rewind` do not restore in-process teammates | ask the lead to create new teammates |
| PowerShell truncates the prompt | a long prompt passed as an argument | keep the prompt in a file, like `run-team.ps1` does |
| Too expensive | every teammate is a full session | shrink the team, size tasks sensibly, or switch to lesson 1 or 2 |
| The lead sits on "waiting for a response to the shutdown request" forever (seen for real) | teammates agreed to shut down but the lead did not get the notification | tell the lead to commit now without waiting; fix `LEAD-PROMPT.md` so it commits before asking for shutdown |
| Two teammates stand still right at the start (seen for real) | a compound command `cd "..." && cat ...` was held for approval; the prompt sits in the lead session | approve it in the lead session; pre-allow `ls`, `cat`, `cd` and drop unneeded deny rules |
| The lead says it has no `TaskCreate` (seen for real) | the task-list tool is not available in the lead session | the lead keeps the task list in its replies; the team still works, but Ctrl+T has nothing to show |
| Three crossing contract proposals (seen for real) | the teammates all sent proposals at once | usually resolves itself in tens of seconds; for a tidier flow, assign one person (for example `backend`) to propose first |

Other documented limits: a session can have only **one team**; teammates **cannot** create teammates; the lead cannot be changed;
you cannot set a per-teammate permission mode at creation.

## 11. Extension exercises

1. **Change the requirements midway.** Once the team has agreed the contract, tell the lead: "add a feature to reset the vote counts". Watch who messages whom and how the contract changes.
2. **Add a fourth person**: a `security` teammate who only reviews and edits no files, scanning `server.py` for problems (file names, input handling, concurrency). Edit `LEAD-PROMPT.md`.
3. **Hypothesis-driven debugging.** Plant a bug on purpose (for example remove the lock when incrementing votes), give each of the three teammates one hypothesis and tell them to challenge each other.
4. **A quality gate with a hook.** Use a `TaskCompleted` hook to block marking a task done unless `python -m unittest test_e2e` is green (exit with code 2 to send feedback).
5. **Same task, three ways.** Do this task with lesson 1 and lesson 2 and grade with the same `hidden_check.py`; build a table of time, tokens and number of agreements needed.
6. **Tell the story to someone else.** From `count_team.py`, write 5 lines on "how the contract was agreed": who proposed, who objected, when it was settled.
