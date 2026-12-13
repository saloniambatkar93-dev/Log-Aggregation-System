# Runs the automated backend tests
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
& "$root\backend\.venv\Scripts\python.exe" -m pytest -v
