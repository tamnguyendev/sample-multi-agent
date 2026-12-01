An independent reviewer (a different tool, which cannot see your conversation) reviewed your last commit against `SPEC.md`
and reported the findings below.

For EACH finding:
- Re-check it against `SPEC.md` yourself. Preferably write a reproducing test first.
- If it is a real bug, fix the code and keep that test.
- If it is not a bug (the reviewer misread the spec), reject it and do not change anything.

Run `python -m unittest test_split_bill -v` again until it is green, then `git add -A` and `git commit -m "Fix after review"`.
If you fixed nothing, no commit is needed.

At the end of your answer print exactly one ```json block: an array `[{"n": <finding number, starting at 1>, "decision": "accept" or "reject",
"reason": "..."}]`.

The findings:
