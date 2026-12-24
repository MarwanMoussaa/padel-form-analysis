# Runs every check. Stops at the first failure.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"

$python = "$root\backend\.venv\Scripts\python.exe"
& $python -m ruff check "$root\backend"
if ($LASTEXITCODE) { throw 'Backend lint failed' }
& $python -m ruff format --check "$root\backend"
if ($LASTEXITCODE) { throw 'Backend formatting failed. Fix it with: python -m ruff format backend' }
& $python -m pytest -q "$root\backend"
if ($LASTEXITCODE) { throw 'Backend tests failed' }
$tracker = "$root\ml\.venv\Scripts\python.exe"
if (Test-Path $tracker) {
    Push-Location "$root\ml"
    try {
        & $tracker -m ruff check .
        if ($LASTEXITCODE) { throw 'Tracker lint failed' }
        & $tracker -m ruff format --check .
        if ($LASTEXITCODE) { throw 'Tracker formatting failed. Fix it with: python -m ruff format ml' }
        & $tracker -m pytest -q
        if ($LASTEXITCODE) { throw 'Tracker tests failed' }
    } finally { Pop-Location }
} else { 'Skipping the tracker. Install it with scripts\install-tracker.ps1' }
npm --prefix "$root\web" run lint
if ($LASTEXITCODE) { throw 'Web lint failed. Fix formatting with: npm --prefix web run format' }
npm --prefix "$root\web" test
if ($LASTEXITCODE) { throw 'Web tests failed' }
npm --prefix "$root\web" run build
if ($LASTEXITCODE) { throw 'Web build failed' }
