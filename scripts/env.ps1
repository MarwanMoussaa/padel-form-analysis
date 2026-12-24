# Loads the project's tools into this PowerShell window only: . .\scripts\env.ps1
$root = Split-Path $PSScriptRoot -Parent
$tools = Join-Path $root '.tools'

$env:PATH = "$tools\python;$tools\python\Scripts;$tools\node;$tools\ffmpeg\bin;$env:PATH"

# Keep downloads and temporary files off C:
$env:PIP_CACHE_DIR = "$tools\cache\pip"
$env:npm_config_cache = "$tools\cache\npm"
$env:HF_HOME = "$tools\cache\huggingface"
$env:TORCH_HOME = "$tools\cache\torch"
$env:CUDA_CACHE_PATH = "$tools\cache\cuda"
$env:TEMP = "$tools\tmp"
$env:TMP = "$tools\tmp"
foreach ($dir in $env:PIP_CACHE_DIR, $env:npm_config_cache, $env:HF_HOME, $env:TORCH_HOME, $env:TEMP) {
    New-Item -ItemType Directory -Force $dir | Out-Null
}
