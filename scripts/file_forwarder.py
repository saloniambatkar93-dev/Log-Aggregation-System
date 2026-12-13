"""Optional Linux/server log integration: follow a log file (like `tail -f`) and forward new lines.

  python scripts/file_forwarder.py /var/log/syslog --service syslog
"""
import argparse
import os
import time
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("path")
ap.add_argument("--service", required=True)
ap.add_argument("--url", default=os.getenv("LOG_SERVER_URL", "http://localhost:8000"))
ap.add_argument("--key", default=os.getenv("API_KEY", "demo-api-key-change-me"))
args = ap.parse_args()

with open(args.path, encoding="utf-8", errors="replace") as f:
    f.seek(0, os.SEEK_END)                         # start at the end: only NEW lines are sent
    print(f"Following {args.path} ...")
    while True:
        lines = [l.rstrip() for l in f.readlines() if l.strip()]
        if lines:
            req = urllib.request.Request(f"{args.url}/api/v1/ingest/text?service={args.service}",
                                         data="\n".join(lines[:1000]).encode(), method="POST",
                                         headers={"X-API-Key": args.key, "Content-Type": "text/plain"})
            try:
                urllib.request.urlopen(req, timeout=10).read()
            except Exception as exc:
                print("send failed:", exc)
        time.sleep(1)
