# Lesson 3. Agent Teams: when the parts have to agree with each other

**You will learn**
- What an Agent Team is, and how it differs from subagents (lesson 1) and separate sessions (lesson 2).
- How to turn the experimental feature on and start a team with one script.
- How to watch teammates talk to each other, and what to do at the trust-folder prompt and at permission prompts.
- How to score the result with a hidden check and count messages, tokens and time from the transcripts.
- What to do when the lead hangs while waiting for shutdown confirmations.

**Before you start**
- Tools: Windows, PowerShell, git, Python 3, Claude Code signed in. Install and check them with [START-HERE.md](START-HERE.md#2-install-and-check-the-tools).
- Read [START-HERE.md](START-HERE.md#1-words-you-will-meet) first if words like *lead*, *teammate* or *subagent* are new.
- Lessons 1 and 2 are recommended but not required: this lesson says when to use a team instead of them.

**Time:** about 30 minutes in total. The team itself needed about 5 minutes (297 s) in the English run and about 4 minutes of working
time in the original run.

**Cost:** about 2.03 USD estimated (966,811 weighted tokens) in the English run of Dec 1 2026; about 1.98 USD in the original run.
Agent Teams cannot run with `claude -p`, so the English run was started by hand in a terminal with `run-team.ps1`. On a subscription
login you are not billed that amount; it is an API-price estimate. This is the most token-hungry of the three approaches.

> **Numbers note.** This lesson has two real runs, labeled everywhere: the **English version** (run `en-1`, Dec 1 2026, started by hand
> with `run-team.ps1`) and the **original Vietnamese version** (`run-1`, Nov 30 2026; prompts, identifiers and file names quoted from it
> are translated). Same machine: Windows 11, Claude Code 2.1.332, model sonnet. One run each is only an illustration.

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
And when the work does **not require** agreement, the lab's teammates **rarely message each other**. They do their part and report to the lead.
That is why this lesson picks a task where the three parts cannot be finished without agreeing first.

The official documentation recommends teams of 3 to 5 people, about 5 to 6 tasks each, and starting with review or
research work (no code). This lesson uses small coding work because we want to see the agreement happen.

## 3. The files

Everything is already in the `3-agent-teams` folder:

```text
3-agent-teams\
  starter\                 what the team sees
    SPEC.md                product requirements, does NOT fix the API
    CLAUDE.md              team rules
    LEAD-PROMPT.md         the lead's prompt
    .claude\settings.json  just enough permissions, no bypass
  hidden-checks\           the hidden acceptance check; the team must not see it
    hidden_check.py        the check
    reference\             a complete correct solution, to see what a pass looks like
  run-team.ps1             launch script
  count_team.py            counts the numbers from the transcripts
```

Open each file in `starter` and read them once. Three main points:

- **`SPEC.md`** deliberately does **not** give API paths or the JSON shape. It only states the required behavior
  (a page at `/`, voting raises the count by exactly 1, a non-existent option gives a 4xx error, 20 concurrent votes lose no vote)
  and a **machine-readable JSON block template** so `backend` can write the contract into `API-CONTRACT.md`.
- **`CLAUDE.md`** sets the rules: the lead writes no code; each teammate edits only their own files; agree on the contract before
  writing code; tests must really run.
- **`.claude\settings.json`** allows `python`, `ls`, `cat`, `cd`, a few needed `git` commands, and denies `git push`, `pip`, `rm -rf`.
  The permission mode is `acceptEdits` (file edits are allowed without asking). No bypass.

Why pre-grant permissions? Teammates **inherit the lead's permission mode**, and a teammate's permission prompt surfaces in the lead's session.
Without pre-granted permissions you would have to click constantly.

## 4. Run it

### Step 1. Check the free parts first (optional but recommended)

Before spending tokens, confirm the hidden check works on the bundled reference solution. Open PowerShell in the `3-agent-teams` folder:

```powershell
cd <repo>\3-agent-teams
python -I .\hidden-checks\hidden_check.py .\hidden-checks\reference
```

**Expected output** (verified on the reference solution of this repo; no AI is called):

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

The check starts the real server on a free port and really votes, including 20 concurrent votes.

### Step 2. Start the team

Open PowerShell, stand in the repository root (the folder that contains `3-agent-teams`), and run exactly one line:

```powershell
powershell -ExecutionPolicy Bypass -File ".\3-agent-teams\run-team.ps1"
```

Optional parameters of `run-team.ps1`:

| Parameter | Default | Meaning |
|---|---|---|
| `-Name` | `run-1` | Name of the run folder under `3-agent-teams\runs\`. Use a new name for every run. |
| `-Model` | `sonnet` | Model for the lead (teammates follow it). |
| `-PythonDir` | empty | A folder that holds a real `python.exe`. Needed only if `python` on your PATH is the Microsoft Store alias; the script also looks in `%LOCALAPPDATA%\Programs\Python` by itself. |
| `-Clean` | off | Delete an old run folder with the same name before starting. |

The script does this, in order:

1. Creates `runs\<name>` (a copy of `starter`) inside `3-agent-teams`, runs `git init` and makes the first commit.
2. Sets `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` for this PowerShell window only. This is the switch that turns Agent Teams on.
3. Opens `claude` interactively with `--permission-mode acceptEdits --setting-sources project` and **one short ASCII sentence** telling it to read `LEAD-PROMPT.md`.

**Expected output** (before the Claude screen opens): lines like these, then the Claude Code screen.

```text
Run folder: <repo>\3-agent-teams\runs\run-1
claude will ask whether you trust this folder: choose Yes, I trust this folder (only because you copied and read the starter).
Watching teammates: Up/Down selects a teammate below the input box, Enter opens it, Esc leaves.
When done, leave claude (/exit) and run count_team.py to count the numbers.
```

Why does the prompt live in a file instead of being passed directly? PowerShell 5.1 cuts command-line arguments at a double quote
and can corrupt accented text. The original run was bitten by this: the lead received only half a sentence and went looking for work elsewhere.
A short sentence with no accents and no quotes is safe.

You can also turn the feature on yourself, for example when you start `claude` by hand. Only for the current PowerShell window:

```powershell
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"
```

Or permanently in `settings.json` (user-level or project-level):

```json
{
  "env": {
    "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
  }
}
```

Note: when the flag is on, a subagent that Claude **gives a name** (the `name` parameter of the `Agent` tool) runs as a teammate.
A team can appear even when you did not ask for one. To turn it off, set the value to `"0"`.

### Step 3. Answer the trust-folder prompt

The first time, `claude` asks whether you trust this folder (because it contains `.claude\settings.json`).
You just copied the folder from `starter`, which you read in section 3, so choose **Yes, I trust this folder**.
Do not choose it blindly for an unfamiliar folder: a folder can carry settings that run commands.

**Expected result:** the prompt disappears, the lead reads `LEAD-PROMPT.md`, creates three teammates (`backend`, `frontend`, `tester`) and creates tasks.
You do not have to type anything more for the work itself.

If you start a second run while the first session is still open, the script stops with `... already exists`. Close the first
session or use a different `-Name`. The original run hit exactly this when the first session was waiting on the trust-folder prompt in another window.

### Step 4. Handle permission prompts

`settings.json` allows the commands the team needs, so most work runs without asking. A prompt can still appear when a teammate runs
a command the rules do not cover, for example a compound command such as `cd "..." && cat SPEC.md` (older versions of the starter did not allow
`cd` and `cat`; two teammates then waited about 70 seconds for approval). Because teammates inherit the lead's session, **the prompt appears in the lead's window**,
not in the teammate's.

What to do: read the command in the prompt, and if it is part of the task (reading files, running `python`, `git add`/`commit`), approve it.
If you see a prompt for something unexpected (deleting files, pushing, installing packages), refuse it. If prompts keep coming for the same safe command,
add an `allow` rule to the run's `.claude\settings.json`.

### Step 5. Watch the conversation live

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
3. Ctrl+T to see the tasks: once the "agree on the contract" task is done, the other tasks open.
   In the original run the lead session had no `TaskCreate` tool, so the lead kept the task list in its own replies and Ctrl+T was empty.
4. An idle teammate's row hides after about 30 seconds when the whole team is idle. The teammate **is still running**; message it by name and the row returns.

Typing into a teammate you are viewing sends the message **to that teammate**, not to the lead. You can disturb the contract they just agreed.
The first time, only **watch**; do not intervene.

**Expected result:** you see messages between teammates (the original run had 19 teammate-to-teammate messages), then each finished teammate shows in
the lead session as a line `Teammate @name finished` with a summary. The whole team phase took about 4 minutes of working time in the original run.

**Split panes.** The documentation describes a mode with one pane per teammate, but it needs **tmux** or iTerm2. tmux works best on macOS
and has limits elsewhere; on Windows with PowerShell use in-process as above. If you still want to try it in an environment with tmux:
set `"teammateMode": "auto"` in `~/.claude/settings.json` and run `claude` inside tmux. This lesson does not use it.

The original run had **auto mode** on (an `auto mode on` line at the bottom of the screen), switched by Shift+Tab during the run.
This lesson does not need it; keeping `acceptEdits` from `settings.json` is enough.

### Step 6. When the lead hangs on shutdown

At the end the lead asks each teammate to shut down. In the original run the lead then **waited forever**. At 12:15:42 it sent shutdown
requests to all three teammates. All three agreed within 2 to 6 seconds (the tool returned "Shutdown approved ... is now exiting"),
but the lead only received the notification `frontend has shut down`. It ended its turn with a line saying it was waiting for `backend` and `tester`,
nothing woke it up again, and it sat that way for more than 3 hours, without having committed.

You recognise it like this: the lead's last line says it is waiting for shutdown confirmations, the input box is idle, and nothing changes for a minute or two.

**What to type** in the lead's input box, in plain words:

```text
You do not need to wait for the teammates to shut down. Commit now and finish.
```

In the original run the lead committed within 8 seconds. The current `LEAD-PROMPT.md` was changed after that run: it writes `RESULT.md` and
commits **first**, only then sends shutdown requests, and does not wait for confirmation. The English run confirms the fix: the lead committed,
sent the three shutdown requests at 270 s, all three teammates approved at 273 s, and nothing hung. Still, do not fully trust shutdown
confirmations; check the agent panel or the transcripts.

To stop one teammate yourself: select it in the agent panel and press `x`.

### Step 7. Check the result

Leave the `claude` session with `/exit`. Then open a **second** PowerShell window (or the same one, now that Claude has exited) and stand in `3-agent-teams`.

**7a. The hidden check**, which reads the `API-CONTRACT.md` the team agreed on:

```powershell
cd <repo>\3-agent-teams
python -I .\hidden-checks\hidden_check.py .\runs\run-1
```

**Expected output:** the same K1-K12 list as in Step 1, ending with `Total: 12/12 checks passed`. The original run got exactly this, both before and after
the commit, with no fix round. A line that starts with `FAIL` names the check that failed (for example K10 means a vote was lost under concurrency).

**7b. Click through it yourself** in a browser:

```powershell
cd .\runs\run-1
python server.py --port 8000
```

Open `http://127.0.0.1:8000/`. **Expected result:** a list of options; clicking one raises its vote count by 1 without a page reload.
Stop the server with Ctrl+C.

**7c. Read `API-CONTRACT.md` and `RESULT.md`.** Does the contract match `server.py` and `index.html`?
(The original run had no `RESULT.md`: the lead hung before that step. The current starter writes it before shutdown.)

**7d. Count the numbers** with `count_team.py`, from the `3-agent-teams` folder:

```powershell
cd <repo>\3-agent-teams
python -I count_team.py runs\run-1
```

The script reads the transcripts in `~\.claude\projects\<folder path, every non-alphanumeric character replaced by "-">\`:
the lead's `<session id>.jsonl` and each teammate's `<session id>\subagents\agent-a<name>-<hash>.jsonl`. It prints:

- the number of teammates, and the time from the first to the last transcript line;
- the number of `SendMessage` messages: teammate to teammate, teammate to lead, lead to teammate;
- one line per message: `who -> who: summary`, in time order;
- tokens per person and in total. **Weighted tokens** = `in + 2 x cache_write + 0.1 x cache_read + 5 x out`,
  converted to USD with the factor `2.1e-6` (sonnet). This is an **estimate**, not a bill;
- the files each person wrote, with a warning if the lead wrote code files (`.py .html .js .css .ts`).

Options: `--json` for machine-readable output, `--session <session id prefix>` if the folder has several sessions,
`--project-dir <transcript folder>` to point at the transcript folder directly, `--usd-per-token` to change the USD factor.
The time includes moments when the session was waiting for you (a permission prompt, a hung shutdown), so treat it as an upper bound.

### Step 8. Clean up

1. Make sure you left the session with `/exit`. The team configuration folder (`~\.claude\teams\...`) is cleaned up when the session ends;
   there is no separate "delete team" command.
2. Check that no Python server was left behind:

   ```powershell
   Get-Process python -ErrorAction SilentlyContinue | Select-Object Id, StartTime, Path
   ```

   **Expected output:** nothing, or only Python processes you started yourself. If you see one this run left behind, stop it with `Stop-Process -Id <Id>`.
3. The task list stays in `~\.claude\tasks\session-<first 8 characters of the session id>\` after the session ends; delete it yourself if you like.
4. To delete the run folder: `Remove-Item -Recurse -Force ".\runs\run-1"` (from `3-agent-teams`).

To run again, add `-Name run-2` or `-Clean` (delete the old run with the same name).

## 5. Troubleshooting

| Symptom | Usual cause | Fix |
|---|---|---|
| No teammates appear | the flag is not on; or you used `claude -p`; or the lead used ordinary subagents | check `$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`; run interactively; tell the lead: "use an agent team, create named teammates" |
| `... already exists` from the script | an old run folder with the same name | use a different `-Name`, or add `-Clean`; do not start a second run while the first session is still open |
| `Cannot find the claude command` | Claude Code not installed or not on PATH | install and sign in (see START-HERE); the script also looks in `%USERPROFILE%\.local\bin\claude.exe` |
| Tests do not run, Microsoft Store opens | `python` is the WindowsApps alias | pass `-PythonDir "C:\path\to\python\folder"` |
| The lead sits on "waiting for a response to the shutdown request" forever (seen for real) | teammates agreed to shut down but the lead did not get the notification | tell the lead to commit now without waiting (Step 6); the current `LEAD-PROMPT.md` commits before asking for shutdown |
| Two teammates stand still right at the start (seen for real) | a compound command `cd "..." && cat ...` was held for approval; the prompt sits in the lead session | approve it in the lead session; pre-allow `ls`, `cat`, `cd` (the current starter does) |
| The lead says it has no `TaskCreate` (seen for real) | the task-list tool is not available in the lead session | the lead keeps the task list in its replies; the team still works, but Ctrl+T has nothing to show |
| Three crossing contract proposals (seen for real) | the teammates all sent proposals at once | usually resolves itself in tens of seconds; for a tidier flow, assign one person (for example `backend`) to propose first |
| The lead received half a sentence (seen for real) | a long or accented prompt passed as a PowerShell argument | keep the prompt in a file, like `run-team.ps1` does |
| The lead writes code itself | it saw teammates being slow and did the work for them | tell the lead: "wait for the teammates to finish before continuing"; `count_team.py` will warn |
| A teammate does not answer | it got a message but has no reason to reply; or it stopped early after an error | press Enter on the teammate to read its log and message it again; or tell the lead to create a replacement |
| A task is stuck | the teammate forgot to mark it done | Ctrl+T to look; check whether the work is done; ask the lead to nudge or update the task |
| The lead says "done" when it is not | the lead ended early | tell it: "continue, not all three tasks are done" |
| Constant permission prompts | a missing `allow` rule | add it to the run's `.claude\settings.json`; the prompt appears in the lead session |
| The lead follows strange instructions | a machine-wide user-level CLAUDE.md loaded into every session | the prompt already says to ignore it, and `--setting-sources project` skips user-level settings; if it still strays, stop it and message it again |
| Edits overwrite each other | two teammates edit the same file | split files by owner; `CLAUDE.md` already forbids it |
| After `/resume` the lead calls teammates that no longer exist | `/resume` and `/rewind` do not restore in-process teammates | ask the lead to create new teammates |
| Too expensive | every teammate is a full session | shrink the team, size tasks sensibly, or switch to lesson 1 or 2 |

Other documented limits: a session can have only **one team**; teammates **cannot** create teammates; the lead cannot be changed;
you cannot set a per-teammate permission mode at creation.

## 6. Numbers

Two runs, one per version, sonnet model, subscription login. **English version:** run `en-1`, Dec 1 2026, current starter.
**Original version:** run `run-1` of the original Vietnamese version, Nov 30 2026, an older starter (see below).

| Measure | English version (`en-1`, Dec 1 2026) | Original version (`run-1`, Nov 30 2026) |
|---|---|---|
| Teammates | 3 | 3 |
| Messages teammate -> teammate | 22 | 19 |
| Messages teammate -> lead | 8 (work reports, then 3 shutdown approvals) | 7 (4 work reports, 3 agreements to shut down) |
| Messages lead -> teammate | 5: 2 requests for a completion report, 3 shutdown requests | 3, all three shutdown requests. Apart from the prompts at creation, the lead sent no work messages |
| Time printed by `count_team.py` | 297 s (4 min 57 s), first to last transcript line; no hang at shutdown | 11,392 s. This includes more than 3 hours of the lead waiting for shutdown (Step 6); the working time was 3 min 50 s, of which about 70 s was two teammates waiting for permission approval |
| Weighted tokens | 966,811, about 2.03 USD estimated. Lead 375 thousand, `backend` 231 thousand, `frontend` 186 thousand, `tester` 175 thousand | 943,835, about 1.98 USD estimated. Lead 400 thousand, `backend` 205 thousand, `tester` 173 thousand, `frontend` 166 thousand |
| Lead wrote code files | No (it wrote only `RESULT.md`) | No |
| Hidden check | 12/12 (K1-K12 all PASS) | 12/12 |
| Fix rounds | 0 | 0 |
| The team's own test file | `test_e2e.py`: 7 tests, all green | `test_e2e.py`: 10 tests, all green |
| Commit | one commit, `poll app`: `API-CONTRACT.md`, `RESULT.md`, `index.html`, `server.py`, `test_e2e.py` | committed only after a human nudge (Step 6) |

What the English run's `RESULT.md` noted by itself: the page was not opened in a real browser (`frontend` and `tester` ran the page
script in Node with a stub DOM); `backend` and `frontend` used temporary check scripts in their session scratchpad, outside the run
folder, although `CLAUDE.md` says not to work outside it; and no shared task list was created because `TaskCreate` was not available,
so the lead tracked the tasks itself.

The original run used an older starter that also had a deny rule for `Read(./.env)` and did not yet allow `ls`, `cat`, `cd`; that is why two teammates waited for approval.
The current starter fixes this.

The lead used the most tokens even though it wrote no code: it reads every teammate's report and re-verifies. While waiting, the session does not call the model, so waiting costs nothing extra.

### How the contract was agreed

This is the part only Agent Teams has. What really happened in the original run, with times from the transcripts (UTC):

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

**The English run (`en-1`) went the same way.** At 0-5 s (from the first transcript line) all three teammates sent proposals at once,
so they crossed again. They differed only in the error message for an unknown id. By 14 s all three had agreed on `backend`'s
version: `GET /api/options` returning `{"options": [...]}`, `POST /api/options/{id}/vote` with no body, and
`404 {"error": "option not found"}` for an unknown id. `backend` wrote `API-CONTRACT.md` and `server.py` at 32 s. The lead did not
intervene. No permission prompt held anyone up this time, because the current starter pre-allows `ls`, `cat` and `cd`.
The lead only observed, noting in its own session that all three had sent proposals at once so the proposals crossed, that the messages between
them would wake each other up, and that it was leaving them to settle it.

`tester`'s `request_queue_size` hint is also worth noticing: the testing teammate thought about concurrent load and warned
the server's author before the code was written. That is the kind of exchange lessons 1 and 2 do not have.

## 7. Extension exercises

1. **Change the requirements midway.** Once the team has agreed the contract, tell the lead: "add a feature to reset the vote counts". Watch who messages whom and how the contract changes.
2. **Add a fourth person**: a `security` teammate who only reviews and edits no files, scanning `server.py` for problems (file names, input handling, concurrency). Edit `LEAD-PROMPT.md`.
3. **Hypothesis-driven debugging.** Plant a bug on purpose (for example remove the lock when incrementing votes), give each of the three teammates one hypothesis and tell them to challenge each other.
4. **A quality gate with a hook.** Use a `TaskCompleted` hook to block marking a task done unless `python -m unittest test_e2e` is green (exit with code 2 to send feedback).
5. **Same task, three ways.** Do this task with lesson 1 and lesson 2 and grade with the same `hidden_check.py`; build a table of time, tokens and number of agreements needed. Before that, let the other two approaches **settle the API themselves** (one person writing both sides is not an agreement).
6. **Tell the story to someone else.** From `count_team.py`, write 5 lines on "how the contract was agreed": who proposed, who objected, when it was settled.
