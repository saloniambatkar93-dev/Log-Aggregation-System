# Demo mode: opens the backend and the frontend in two PowerShell windows, then opens the browser.
$root = Split-Path -Parent $PSScriptRoot
$env:DEMO_MODE = "true"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$root\scripts\run_backend.ps1`""
Start-Sleep -Seconds 4
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$root\scripts\run_frontend.ps1`""
Start-Sleep -Seconds 6
Start-Process "http://localhost:5173"
Write-Host "Demo started. Close the two new PowerShell windows to stop it."
