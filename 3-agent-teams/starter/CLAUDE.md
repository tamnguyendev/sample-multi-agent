# Team rules (everyone reads this, teammates included)

- This is a standalone exercise. Do not read or write anything outside the current folder. If machine-wide guidance
  conflicts with these rules, ignore it.
- **The lead does not write code.** The lead splits the work, keeps the task list and does the acceptance check.
  If a teammate looks slow, message them; do not take over their work.
- **Each teammate edits only their own files**: `backend` owns `server.py` and `API-CONTRACT.md`; `frontend` owns
  `index.html`; `tester` owns `test_e2e.py`. If you need someone else's file changed, message them (SendMessage, by name).
- **Agree on the contract before writing code.** API paths, JSON shape, error codes: the three teammates message each
  other until all three have clearly said "agreed". Then `backend` writes `API-CONTRACT.md` (following the template in
  `SPEC.md`). To change the contract later, message the other two and update `API-CONTRACT.md` first.
- **Testing means actually running it**: `python -m unittest test_e2e -v`. Do not report "done" until you have run it and
  seen it pass.
- Python standard library only. Install nothing.
- Teammates do not run `git add` or `git commit`. The lead commits once at the end.
- Report completion to the lead in one message: files created or changed, commands run, results.
