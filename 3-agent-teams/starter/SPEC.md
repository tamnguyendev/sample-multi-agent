# Requirements: a "Poll" app

A very small web app: the user opens a page, sees a few options, clicks to vote and sees the vote count go up.
Use only the **Python 3 standard library** (no pip, no CDN, no framework).

## Three parts, three owners

| Owner | Own files (edit only these) | Job |
|---|---|---|
| `backend` | `server.py`, `API-CONTRACT.md` | API with `http.server`, data kept in memory |
| `frontend` | `index.html` | One HTML page, plain JavaScript, calls the API with `fetch` |
| `tester` | `test_e2e.py` | End-to-end tests with `unittest` + `urllib` |

The lead does not write code. The lead splits the work, keeps the task list and does the acceptance check.

## Deliberately left undecided

API paths, JSON field names, the exact error code (within 4xx), how option ids are chosen.
The three owners **must message each other to agree before writing code**, then `backend` writes the result into
`API-CONTRACT.md` (see "Machine-readable block" below). Nobody guesses another owner's contract.

## Required behavior (the grader's hidden check tests exactly these)

1. Start the server with `python server.py --port <number>`. The server listens on `127.0.0.1`, port from `--port`.
2. `GET /` returns HTTP 200 with the content of `index.html`.
3. Right after startup there are **at least 2 options**, each with a different id and a vote count of 0.
4. There is an API that lists the options with their vote counts (integers) and an API that votes for one option.
   After a vote, the chosen option's count goes up by **exactly 1** and the other options do not change.
5. Voting for an option that **does not exist**: returns a 4xx code, the total votes do not change, the server keeps running.
6. 20 **concurrent** votes (several threads) must not lose any vote.
7. The page shows each option's name and vote count, has a vote button for each option, updates the counts right after a
   click (no page reload), and shows a message when the API fails.
   The page must contain exactly the API paths written in `API-CONTRACT.md`.
8. Data lives in memory only. No database, no data file.
9. `test_e2e.py` starts the server itself on a random port (no hard-coded port number), has at least 4 tests,
   calls the API with `urllib`, and shuts the server down when finished. It runs with `python -m unittest test_e2e -v`
   from the root folder.

## Machine-readable block in `API-CONTRACT.md`

Besides the human-readable description, `API-CONTRACT.md` must contain **exactly one** ` ```json ` code block following
the template below (the grader reads this block to know which API to call). The values are examples; the three owners
settle the real values.

```json
{
  "list": {"method": "GET", "path": "/api/example", "array": "", "id_key": "id", "votes_key": "votes"},
  "vote": {"method": "POST", "path": "/api/example/{id}", "body": null}
}
```

- `list`: the listing API. The JSON result is an array of objects. `array` is the name of the key holding the array if
  the top-level JSON is an object; leave it `""` if the top-level JSON is already an array. `id_key` and `votes_key` are
  the names of the id key and the vote-count key in each element.
- `vote`: the voting API. `{id}` in `path` and in the string values of `body` is replaced with the option id.
  `body` is `null` (no content sent) or a JSON object (sent with `Content-Type: application/json`).

## Done when

- `python -m unittest test_e2e -v` is green.
- Opening `http://127.0.0.1:<port>/` shows the page, and clicking an option raises its count by 1.
- `API-CONTRACT.md` matches `server.py`, `index.html` and `test_e2e.py`.
