# Starts the dashboard on http://localhost:5173
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\frontend"
npm run dev
