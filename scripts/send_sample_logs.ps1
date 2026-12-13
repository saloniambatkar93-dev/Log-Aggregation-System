# Sends the sample files to the running server (backend must be running).
$root = Split-Path -Parent $PSScriptRoot
$py = "$root\backend\.venv\Scripts\python.exe"
& $py "$root\scripts\send_logs.py" "$root\sample_logs\sample_logs.jsonl"
& $py "$root\scripts\send_logs.py" "$root\sample_logs\sample_plain.log" --service legacy-app
& $py "$root\scripts\send_logs.py" "$root\sample_logs\sample_invalid.jsonl"   # shows validation: 1 accepted, 3 rejected
