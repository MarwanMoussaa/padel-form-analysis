# Regenerates the web app's API types after a change to the backend's routes or schemas.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"

& "$root\backend\.venv\Scripts\python.exe" -m app.export_schema "$root\web\openapi.json"
if ($LASTEXITCODE) { throw 'Exporting the API description failed' }
npm --prefix "$root\web" run types
if ($LASTEXITCODE) { throw 'Generating the types failed' }
