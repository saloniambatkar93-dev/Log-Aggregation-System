"""Create sample log files in /sample_logs.   Run:  python scripts/generate_sample_logs.py"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services import demo_data  # noqa: E402

out = ROOT / "sample_logs"
out.mkdir(exist_ok=True)

entries = demo_data.generate(1500, days=3, seed=42, end=datetime(2026, 12, 13, 12, 0, 0))

with open(out / "sample_logs.jsonl", "w", encoding="utf-8") as f:       # one JSON log per line
    for e in entries:
        f.write(json.dumps(e) + "\n")

with open(out / "sample_logs.json", "w", encoding="utf-8") as f:        # one JSON array (ready for POST /ingest)
    json.dump(entries[:500], f, indent=2)

with open(out / "sample_plain.log", "w", encoding="utf-8") as f:        # plain-text format
    for e in entries[:400]:
        ts = e["timestamp"].replace("T", " ").replace("Z", "")
        f.write(f"{ts} {e['level']} {e['service']}: {e['message']}\n")

with open(out / "sample_invalid.jsonl", "w", encoding="utf-8") as f:    # to demo validation
    f.write('{"message": "", "service": "demo", "level": "INFO"}\n')
    f.write('{"message": "no service here", "level": "INFO"}\n')
    f.write('{"message": "bad level", "service": "demo", "level": "LOUD"}\n')
    f.write('{"message": "this one is fine", "service": "demo", "level": "INFO"}\n')

print(f"Wrote {len(entries)} entries to {out}")
