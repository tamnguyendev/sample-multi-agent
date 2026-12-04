# Start here

This page gets you from zero to your first multi-agent run in about 30 minutes. Read it once before the lessons.

**You will learn:** the words the lessons use, how to install and check the tools, which lesson to take first, and how to
run one small demo end to end.

## 1. Words you will meet

| Word | Meaning in this tutorial |
|---|---|
| **Agent** | An AI model that works in a loop: it reads files, runs commands, edits code, and decides the next step itself. Claude Code and Codex CLI are agents. |
| **Session** | One running conversation with an agent. It has its own context (what it has read and said so far). |
| **Lead** | The part that splits the work and hands it out. It can be an agent session (lessons 1, 3, 5) or a plain Python script (lessons 2, 4). |
| **Subagent** | A helper agent the lead starts for one job. It starts with a clean context, does the job, and returns one final report to the lead. In Claude Code the lead starts it with the `Agent` tool; in Codex with `spawn_agent`. |
| **Executor** | The subagent or session that writes code for one task. |
| **Reviewer** | The subagent or session that checks the executor's change against the task. It does not edit files. |
| **Teammate** | A member of a Claude Code Agent Team (lesson 3). Unlike a subagent, teammates message each other directly. |
| **Brief / prompt** | The text the lead hands to a subagent. The subagent sees nothing else from the lead, so the brief must stand on its own. |
| **Headless run** | Running an agent without the interactive screen: `claude -p "..."` or `codex exec`. The run stops by itself when the work is done. |
| **Git worktree** | A second working folder of the same git repo, on its own branch. Parallel sessions each get one, so they never edit the same files (lesson 2). |
| **Sandbox** | Limits on what an agent may do. Claude Code uses a list of allowed tools and a permission mode. Codex uses an OS sandbox, e.g. `workspace-write`: write only inside the working folder, no network. |
| **Hidden check suite** | Tests the agents never see. You run them after the agents finish, to score the result honestly. Each lesson has one in `hidden-checks/`. |
| **Seeded bug** | A bug put into code on purpose, so you know the right answer when you measure a reviewer (lessons 4, 5). |
| **Estimated USD** | Claude Code reports `total_cost_usd` for each headless run. On a subscription plan you are not billed this amount; it is the API-price equivalent, useful for comparing runs. |
| **Weighted tokens** | Codex on a ChatGPT plan reports tokens, not money. This tutorial uses: uncached input + 0.1 x cached input + output. Only for comparing runs. |
| **`CLAUDE.md` / `AGENTS.md`** | A rules file the agent reads at start. Claude Code reads `CLAUDE.md`; Codex reads `AGENTS.md`. |

## 2. Install and check the tools

To build the projects yourself from an empty folder, follow the [expense book walkthrough](1-single-session/README.md) and then the [parallel runner walkthrough](2-parallel-sessions/README.md). Each opens with the first commands to run in Terminal.

The recorded benchmarks use Windows with PowerShell. On macOS, Bash and Zsh instructions cover the interactive expense book in [Lesson 1.1](1.1-single-session.md#3-set-up-the-project) and the parallel run, single-session baseline and acceptance checks in [Lesson 2.1](2.1-parallel-sessions.md#macos-walkthrough). Install the tools for your chosen lesson:

| Tool | Needed for | Install |
|---|---|---|
| git 2.30+ | all lessons | <https://git-scm.com/downloads> |
| Python 3.11+ | all lessons | <https://www.python.org/downloads/> (tick "Add python.exe to PATH") |
| Claude Code | lessons 1.1, 2.1, 3, 4 | <https://code.claude.com/docs/en/setup>, then run `claude` once and sign in |
| Codex CLI | lessons 1.2, 2.2, 4, 5 | <https://developers.openai.com/codex/cli>, then `codex login` |

No API key is needed: both tools run on a signed-in account.

Open a **new** PowerShell window and run each check:

```powershell
git --version
```
Expected output: `git version 2.x...`.

```powershell
python --version
```
Expected output: `Python 3.11.x` or newer. If it opens the Microsoft Store or prints nothing, `python` is the Windows Store
stub. Use the full path instead, for example
`& "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" --version`, and use that path wherever the lessons write `python`.

```powershell
claude --version
```
Expected output: `2.x.x (Claude Code)`. If PowerShell says the term is not recognized, the native installer put it in
`%USERPROFILE%\.local\bin`. Run `& "$env:USERPROFILE\.local\bin\claude.exe" --version`, and add that folder to your PATH.
The lesson scripts look there automatically.

```powershell
codex --version
codex login status
```
Expected output: `codex-cli 0.x.x` and a line saying you are logged in.

## 3. Get the code

```powershell
git clone https://github.com/tamnguyendev/sample-multi-agent.git
cd sample-multi-agent
python -I tools\check_repo.py
```

Expected output: the last line is `checked N files: CLEAN`. (`-I` runs Python in isolated mode: it ignores stray modules
in the current folder and your user site-packages. The lessons use it everywhere.)

## 4. Your first run (5 minutes, no AI, free)

Before you spend tokens, check that the lesson 1 project and its hidden checks work on your machine.

**Step 1.** Run the starter project's own tests:

```powershell
cd 1-single-session\starter
python -I -m unittest discover -s tests -t . -q
```

Expected output: `Ran 6 tests` and `OK`.

**Step 2.** Score the unfinished starter with the hidden suite:

```powershell
cd ..
python -I hidden-checks\run_hidden.py starter
```

Expected output: `TOTAL: 2/19`. The five tasks are not done yet, so most checks fail. That is the score the agents will
raise to `TOTAL: 19/19` in lesson 1.1.

**Step 3.** Start [Lesson 1.1 at project setup](1.1-single-session.md#3-set-up-the-project). Make a fresh working copy, pass the six starter tests and commit the baseline. For your first session, ask the lead to do Task 1 and inspect its review. For the measured headless route, proceed from that baseline to step 9. The recorded five-task headless run took about 4-8 minutes and cost an estimated USD 0.85.

## 5. Which lesson first

```text
1.1 one Claude session + subagents   <- start here: cheapest, easiest to watch
 |-- 1.2 the same with Codex
 |-- 5   arbitration and measuring the reviewer (builds on 1.2)
2.1 a script lead + parallel sessions in worktrees
 |-- 2.2 the same with Codex
3   Agent Teams (interactive only)
4   Claude writes, Codex reviews
```

| Lesson | Time | Cost of one run (measured on the English version where marked) |
|---|---|---|
| [1.1](1.1-single-session.md) | 1 hour | about 0.85 USD (English version, measured) |
| [1.2](1.2-single-session-codex.md) | 1 hour | 300-700 thousand weighted tokens |
| [2.1](2.1-parallel-sessions.md) | 1 hour | 0.3-0.5 USD parallel, about 0.2 USD single session |
| [2.2](2.2-parallel-sessions-codex.md) | 45 min | 40-100 thousand weighted tokens |
| [3](3-agent-teams.md) | 1 hour | about 2.03 USD (English version, measured) |
| [4](4-claude-writes-codex-reviews.md) | 1 hour | 0.1-0.5 USD plus Codex tokens |
| [5](5-arbitration-and-measuring-reviewers.md) | 1-2 hours | 300 thousand to 1 million weighted tokens |

If you only have one hour: do 1.1, then read the "Numbers" section of 2.1 and of 5.

## 6. Safety habits for every lesson

- Run agents on a **copy** of the starter, never on the starter itself. Each lesson shows how.
- Keep logs **outside** the repo the agents work in, or the lead may commit them.
- Load only the project's settings: `--setting-sources project` (Claude) or `--ignore-user-config` (Codex). Your own
  user-level rules can otherwise leak into the run and change its behavior.
- Always set a time cap (and for Claude a `--max-budget-usd`). Stop a stuck run by its process id:
  `taskkill /T /F /PID <pid>` kills the process and its children.
