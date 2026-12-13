"""Optional: collect logs from running Docker containers and forward them to the aggregator.

Needs the Docker CLI on this machine. Each container's name becomes the service name.
  python scripts/docker_collector.py            (forward all running containers)
  python scripts/docker_collector.py --only web --only api
Press Ctrl+C to stop.
"""
import argparse
import json
import os
import subprocess
import threading
import time
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--url", default=os.getenv("LOG_SERVER_URL", "http://localhost:8000"))
ap.add_argument("--key", default=os.getenv("API_KEY", "demo-api-key-change-me"))
ap.add_argument("--only", action="append", help="container name to follow (repeatable)")
ap.add_argument("--since", default="1m", help="how far back to read at start (e.g. 10m)")
args = ap.parse_args()
followed = set()


def send(service, lines):
    body = "\n".join(lines).encode()
    req = urllib.request.Request(f"{args.url}/api/v1/ingest/text?service={service}", data=body, method="POST",
                                 headers={"X-API-Key": args.key, "Content-Type": "text/plain"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as exc:
        print(f"[{service}] send failed: {exc}")


def follow(name):
    proc = subprocess.Popen(["docker", "logs", "--follow", "--since", args.since, name],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    batch, last = [], time.time()
    for line in proc.stdout:
        batch.append(line.rstrip())
        if len(batch) >= 50 or time.time() - last > 2:
            send(name, batch)
            batch, last = [], time.time()
    if batch:
        send(name, batch)
    followed.discard(name)


print("Watching Docker containers. Ctrl+C to stop.")
try:
    while True:
        out = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
        for name in out.stdout.split():
            if name not in followed and (not args.only or name in args.only):
                followed.add(name)
                threading.Thread(target=follow, args=(name,), daemon=True).start()
                print("following", name)
        time.sleep(10)
except KeyboardInterrupt:
    pass
