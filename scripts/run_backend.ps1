# Starts the API on http://localhost:8000  (API docs: http://localhost:8000/docs)
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
& "$root\backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --port 8000
