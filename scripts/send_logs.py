"""Send a sample log file to a running server (needs only Python, no extra packages).

  python scripts/send_logs.py sample_logs/sample_logs.jsonl
  python scripts/send_logs.py sample_logs/sample_plain.log --service legacy-app
"""
import argparse
import json
import os
import urllib.error
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--url", default=os.getenv("LOG_SERVER_URL", "http://localhost:8000"))
ap.add_argument("--key", default=os.getenv("API_KEY", "demo-api-key-change-me"))
ap.add_argument("--service", default="unknown-app", help="default service for plain-text lines")
ap.add_argument("--batch", type=int, default=500)
args = ap.parse_args()

with open(args.file, encoding="utf-8") as f:
    lines = [l.strip() for l in f if l.strip()]


def post(path, body, content_type):
    req = urllib.request.Request(args.url + path, data=body.encode("utf-8"), method="POST",
                                 headers={"X-API-Key": args.key, "Content-Type": content_type})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.code, "detail": e.read().decode()[:300]}


accepted = rejected = 0
for i in range(0, len(lines), args.batch):
    chunk = lines[i:i + args.batch]
    if chunk[0].startswith("{"):
        result = post("/api/v1/ingest", json.dumps([json.loads(l) if l.startswith("{") else l for l in chunk]),
                      "application/json")
    else:
        result = post(f"/api/v1/ingest/text?service={args.service}", "\n".join(chunk), "text/plain")
    accepted += result.get("accepted", 0)
    rejected += result.get("rejected", 0)
    if "error" in result:
        print("server said:", result)
print(f"Done. accepted={accepted} rejected={rejected}")
