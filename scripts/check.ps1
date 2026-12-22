# Runs every check. Stops at the first failure.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"

$python = "$root\backend\.venv\Scripts\python.exe"
& $python -m ruff check "$root\backend"
if ($LASTEXITCODE) { throw 'Backend lint failed' }
& $python -m pytest -q "$root\backend"
if ($LASTEXITCODE) { throw 'Backend tests failed' }
npm --prefix "$root\web" run build
if ($LASTEXITCODE) { throw 'Web build failed' }
