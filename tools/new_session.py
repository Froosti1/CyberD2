#!/usr/bin/env python3
"""Create a fresh CyberStrike session and print its id.

Usage: new_session.py <port> <title>
"""
import json
import sys
import urllib.request


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "4096"
    title = sys.argv[2] if len(sys.argv) > 2 else "probe"
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/session",
        data=json.dumps({"title": title}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    print(data.get("id", ""))


if __name__ == "__main__":
    main()
