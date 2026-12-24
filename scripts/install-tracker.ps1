# Installs the tracker: PyTorch for the GPU, the models' code and what the tests need. About 3 GB.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"

$venv = "$root\ml\.venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    & "$tools\python\python.exe" -m venv $venv
    if ($LASTEXITCODE) { throw 'Creating the Python environment failed' }
}
$python = "$venv\Scripts\python.exe"
& $python -m pip install --disable-pip-version-check torch torchvision --index-url https://download.pytorch.org/whl/cu132
if ($LASTEXITCODE) { throw 'Installing PyTorch failed' }
& $python -m pip install --disable-pip-version-check -e "$root\ml[dev]"
if ($LASTEXITCODE) { throw 'Installing the tracker failed' }
# Only app.tracks and app.schemas are used here, so the web server is left out
& $python -m pip install --disable-pip-version-check --no-deps -e "$root\backend"
if ($LASTEXITCODE) { throw 'Linking the backend failed' }
