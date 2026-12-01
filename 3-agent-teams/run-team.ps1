# Start one Agent Teams run for the "Poll" lesson (PowerShell 5.1 compatible, ASCII only).
# What the script does: copies starter\ into a new run folder, git init + first commit, turns on the Agent Teams flag,
# opens `claude` INTERACTIVELY.
# Usage (one line, from the repository root):
#   powershell -ExecutionPolicy Bypass -File ".\3-agent-teams\run-team.ps1"
# Optional parameters: -Name run-2   -Model sonnet   -Clean (delete an old run folder with the same name)
#                      -PythonDir "C:\path\to\python\folder" (only if `python` in PATH is the Microsoft Store alias)
param(
    [string]$Name = "run-1",
    [string]$Model = "sonnet",
    [string]$PythonDir = "",
    [switch]$Clean
)
$ErrorActionPreference = "Stop"

$Here     = Split-Path -Parent $MyInvocation.MyCommand.Path
$Starter  = Join-Path $Here "starter"
$RunsRoot = Join-Path $Here "runs"
$Dest     = Join-Path $RunsRoot $Name

# 1. Find claude, python, git
$Claude = $null
$cmd = Get-Command claude -ErrorAction SilentlyContinue
if ($cmd) { $Claude = $cmd.Source }
elseif (Test-Path (Join-Path $env:USERPROFILE ".local\bin\claude.exe")) { $Claude = Join-Path $env:USERPROFILE ".local\bin\claude.exe" }
if (-not $Claude) { throw "Cannot find the claude command. Install Claude Code and sign in first." }
foreach ($tool in "python", "git") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Cannot find $tool in PATH." }
}
if (-not (Test-Path $Starter)) { throw "Cannot find the starter folder: $Starter" }

# 2. Create the run folder
if (Test-Path $Dest) {
    if ($Clean) { Remove-Item -LiteralPath $Dest -Recurse -Force }
    else { throw "$Dest already exists. Use a different -Name or add -Clean." }
}
New-Item -ItemType Directory -Force -Path $RunsRoot | Out-Null
Copy-Item -LiteralPath $Starter -Destination $Dest -Recurse   # also copies the hidden .claude folder

Set-Location -LiteralPath $Dest
git init -q
git add -A
git -c user.name="agent-teams-lab" -c user.email="lab@example.invalid" commit -q -m "starter"
if ($LASTEXITCODE -ne 0) { throw "The first git commit failed." }

# 3. Turn on Agent Teams for this PowerShell session only
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# 3b. On Windows, `python` may be the WindowsApps alias (it opens the Microsoft Store instead of running Python).
#     If so, put a real Python folder first in PATH for this session: -PythonDir, or the newest per-user install.
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if ($py -like "*\WindowsApps\*") {
    $real = $null
    if ($PythonDir -and (Test-Path $PythonDir)) { $real = $PythonDir }
    else {
        $found = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Programs\Python") -Directory -Filter "Python3*" -ErrorAction SilentlyContinue |
                 Sort-Object Name -Descending | Select-Object -First 1
        if ($found) { $real = $found.FullName }
    }
    if ($real) {
        $env:PATH = "$real;$real\Scripts;$env:PATH"
        Write-Host "Using real Python: $real"
    } else {
        Write-Host "Warning: python points to the WindowsApps alias. Install Python 3.10+ from python.org or pass -PythonDir if the tests do not run."
    }
}

Write-Host ""
Write-Host "Run folder: $Dest"
Write-Host "claude will ask whether you trust this folder: choose Yes, I trust this folder (only because you copied and read the starter)."
Write-Host "Watching teammates: Up/Down selects a teammate below the input box, Enter opens it, Esc leaves."
Write-Host "When done, leave claude (/exit) and run count_team.py to count the numbers."
Write-Host ""

# 4. Open claude interactively. The prompt is ASCII only with no quotes: PowerShell 5.1 truncates arguments
#    containing accents or quotes. The full instructions are in LEAD-PROMPT.md; claude reads it from the current folder.
$prompt = "Read the file LEAD-PROMPT.md in this folder and follow every step in it exactly. Start now."
#    --setting-sources project: load only the project's settings, skip the user-level settings and CLAUDE.md
#    (otherwise the session and teammates follow the machine's general rules instead of this lesson's rules).
& $Claude --model $Model --permission-mode acceptEdits --setting-sources project $prompt
