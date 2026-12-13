# One-time setup for Windows. Run from the project root:   .\scripts\setup.ps1
# If PowerShell blocks scripts, first run:  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; Write-Host "Created .env from .env.example" }

Write-Host "`n[1/2] Backend: creating virtual environment and installing packages..."
python -m venv backend\.venv
& backend\.venv\Scripts\python.exe -m pip install --upgrade pip
& backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Write-Host "`n[2/2] Frontend: installing npm packages..."
Push-Location frontend
npm install
Pop-Location

Write-Host "`nSetup finished. Start the app with:  .\scripts\run_demo.ps1"
