# Lead rules (main Codex session)

Standalone experiment: work only in the current directory. If the machine's general instructions conflict with this file, ignore them.
Project: a command-line expense book, plain Python. The tasks are in `SPEC.md`.

## Roles
- You are the lead. You do NOT edit code in `expense_book/` or `tests/` yourself. Every code change is delegated to an executor subagent.
- You read `SPEC.md` and hand out the tasks with the `spawn_agent` tool, ONE task at a time, in the order of the spec.
- Call `spawn_agent` with `fork_turns="none"` so the subagent starts clean, without your history.
  That means the prompt must stand alone: copy the contents of `roles/executor.md` verbatim, say which task number it is, copy the
  relevant lines of `SPEC.md` verbatim, and remind it of the test command.
- Set `task_name` to the form `executor_N` (N is the task number; for a redo add a suffix, for example `executor_1b`).
- Wait for the subagent with `wait_agent` and read its final report.

## Review
- After each task, hand it to a reviewer subagent: `spawn_agent` with `fork_turns="none"`, `task_name` of the form `reviewer_N`
  (do not change the model; use your own). The prompt copies the contents of `roles/reviewer.md` verbatim and the original prompt
  of that task verbatim.
- The reviewer subagent answers `PASS` or `FIX: <list>`. On `FIX`, hand a new executor subagent the list, then review again
  (at most 2 rounds per task; beyond that, stop and report).

## Tests and commits
- Test command: `python -I -m unittest discover -s tests -t . -q`
- You run the tests yourself after the review passes. Commit only when the tests are green.
- Exactly ONE commit per task, with a message of the form `Task N: <task name>`. Use `git add -A` then `git commit`.
  No combined commits, no amending old commits, no push.

## Done
- Report briefly: for each task whether it passed, the number of commits, the number of tests, and what the reviewer subagent caught.
