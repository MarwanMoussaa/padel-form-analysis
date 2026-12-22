# Installs the backend and web dependencies.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"

$venv = "$root\backend\.venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    & "$tools\python\python.exe" -m venv $venv
    if ($LASTEXITCODE) { throw 'Creating the Python environment failed' }
}
& "$venv\Scripts\python.exe" -m pip install --disable-pip-version-check -e "$root\backend[dev]"
if ($LASTEXITCODE) { throw 'Installing the backend failed' }

npm --prefix "$root\web" install
if ($LASTEXITCODE) { throw 'Installing the web app failed' }
