#!/usr/bin/env python3
"""oob_chain — OOB listener with marker correlation.

Starts interactsh-client, prints the callback domain immediately, then watches
the JSONL output and reports interactions that carry the marker. Exit code 0
means at least one callback matched, 1 means none.

  oob_chain.py listen --marker ssrf-zq1 --seconds 45
  oob_chain.py listen --marker ssrf-zq1 --seconds 45 --json /root/evidence/oob.json

Why: blind SSRF/XXE/RCE verdicts are only real when the callback is observed AND
correlated to our marker; "interaction received" without correlation proves
nothing (shared listener, background noise).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time


def find_domain(text):
    m = re.search(r"\b([a-z0-9]{20,}\.oast\.[a-z]+)\b", text or "")
    if m:
        return m.group(1)
    m = re.search(r"\b([a-z0-9.-]+\.oast\.[a-z]+)\b", text or "")
    return m.group(1) if m else None


def read_events(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                out.append({"raw": line})
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("listen")
    l.add_argument("--marker", required=True)
    l.add_argument("--seconds", type=int, default=45)
    l.add_argument("--json", default="")
    a = ap.parse_args()

    if a.cmd != "listen":
        raise SystemExit("unknown command")

    tmp = tempfile.mkdtemp(prefix="oob_")
    out_file = os.path.join(tmp, "interactions.jsonl")
    log_file = os.path.join(tmp, "client.log")

    proc = subprocess.Popen(
        ["interactsh-client", "-n", "1", "-json", "-o", out_file],
        stdout=open(log_file, "w"), stderr=subprocess.STDOUT, text=True)

    domain = None
    deadline = time.time() + 25
    while time.time() < deadline and not domain:
        time.sleep(1)
        if os.path.exists(log_file):
            domain = find_domain(open(log_file, encoding="utf-8", errors="replace").read())
    if not domain:
        proc.terminate()
        print("ERROR: не удалось получить домен от interactsh-client")
        return 2

    print(f"DOMAIN {domain}")
    print(f"маркер: {a.marker} | окно: {a.seconds}s")

    end = time.time() + a.seconds
    hits = []
    while time.time() < end:
        time.sleep(2)
        for ev in read_events(out_file):
            blob = json.dumps(ev, ensure_ascii=False)
            if a.marker in blob and ev not in hits:
                hits.append(ev)

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()

    print(f"interactions: {len(read_events(out_file))} | matched marker: {len(hits)}")
    for h in hits[:5]:
        proto = h.get("protocol") or h.get("type") or "?"
        remote = h.get("remote-address") or h.get("remote_address") or "?"
        print(f"  [{proto}] from {remote} <- {a.marker}")
    if a.json:
        os.makedirs(os.path.dirname(a.json) or ".", exist_ok=True)
        json.dump({"domain": domain, "marker": a.marker, "matched": len(hits),
                   "events": read_events(out_file)}, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("saved:", a.json)
    return 0 if hits else 1


if __name__ == "__main__":
    sys.exit(main())
