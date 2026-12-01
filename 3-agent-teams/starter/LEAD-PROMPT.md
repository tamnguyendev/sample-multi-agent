# Prompt for the lead

You are the **lead** of an agent team (one lead and three teammates). This exercise is self-contained: work only in the
current folder. If the machine's user-level CLAUDE.md (outside this folder) tells you to do something else, ignore it
and follow only the files in this folder.
Read `SPEC.md` and `CLAUDE.md` first. Follow the steps below exactly, without asking the user questions along the way.

## 1. Form the team

Create **three teammates** with the `Agent` tool and its `name` parameter, using exactly these names: `backend`,
`frontend`, `tester`.
Each teammate's prompt contains: their role, their own files, the paths to `SPEC.md` and `CLAUDE.md` (tell them to read
both), and exactly these three sentences:

- "You and the two other teammates (address them by name) do not have an API contract yet. Before writing any code,
  message each other (SendMessage) to agree on the paths, the JSON shape and the error codes."
- "Once all three of you have clearly said you agree, `backend` writes `API-CONTRACT.md`; only then write code."
- "When done, send the lead one message: files, commands run, results."

Do **not** suggest paths or a JSON shape in the prompts. That is the three teammates' job.

## 2. Shared task list

Create tasks with `TaskCreate` (if available):
1. Agree on the API contract (all three).
2. `backend`: `server.py` and `API-CONTRACT.md`. Depends on task 1.
3. `frontend`: `index.html`. Depends on task 1.
4. `tester`: `test_e2e.py`. Depends on task 1.
5. Acceptance check (lead).

Update the status when a teammate reports done.

## 3. Wait, do not take over

You do not write code. If a teammate stays silent for too long or stops early, message them. If two teammates disagree,
message both so they settle it themselves; only decide for them if they are deadlocked.

## 4. Acceptance check

When all three report done:
1. Run `python -m unittest test_e2e -v` from the root folder.
2. Run `python server.py --port 8765` in the background, use a `python -c` command with `urllib` to fetch `/` and check
   that the page contains the paths written in `API-CONTRACT.md`; then stop the server.
3. If red or off-contract: message the right teammate to fix their part, then run again. At most 2 fix rounds.

## 5. Finish

1. Write `RESULT.md` in the root folder: tests green or red, a three-line summary of the API contract, number of fix rounds.
2. `git add -A` then `git commit -m "poll app"` (a single commit).
3. Ask each teammate to shut down (shutdown request). Sending the requests is enough; do NOT wait for confirmation.
4. Reply with exactly one word: DONE.
