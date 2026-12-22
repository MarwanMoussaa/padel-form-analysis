# Starts the API and the web app, and opens the app in the browser. Ctrl+C stops both.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"

$python = "$root\backend\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw 'Run scripts\install.ps1 first' }

$api = Start-Process $python -WorkingDirectory "$root\backend" -NoNewWindow -PassThru `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--reload', '--reload-dir', 'app'
try {
    npm --prefix "$root\web" run start
}
finally {
    # Uvicorn runs the app in a child process, so stop the whole tree
    if (-not $api.HasExited) { taskkill /PID $api.Id /T /F | Out-Null }
}
