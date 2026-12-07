#!/usr/bin/env python3
"""Create a CyberStrike session and submit the wondertech mission prompt asynchronously."""
import json
import sys
import time
import urllib.parse
import urllib.request

import psh2

DIRECTORY = "/root/engagements/wondertech.ua"
MODEL = {"providerID": "ollama", "modelID": "qwen-cyber-27b:latest"}
AGENT = "cyberstrike"


def call(path, payload, timeout=90):
    req = urllib.request.Request(
        psh2.PANEL + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + psh2.TOKEN})
    with urllib.request.urlopen(req, timeout=timeout, context=psh2.CTX) as resp:
        body = resp.read().decode()
        return resp.status, (json.loads(body) if body.strip() else {})


def main():
    prompt = open(sys.argv[1], "r", encoding="utf-8").read()
    q = "?directory=" + urllib.parse.quote(DIRECTORY, safe="")
    last = None
    for attempt in range(4):
        try:
            status, created = call("/session" + q, {"title": "Wondertech mission 2026-11-17",
                                                    "agent": AGENT})
            sid = created.get("id")
            if not sid:
                raise RuntimeError("no session id: %s" % json.dumps(created)[:200])
            print("SESSION:", sid, "http", status)
            status, _ = call("/session/%s/prompt_async%s" % (sid, q), {
                "model": MODEL,
                "agent": AGENT,
                "parts": [{"type": "text", "text": prompt}],
            })
            print("PROMPT_ASYNC: http", status)
            with open("/home/user/mission_session_id.txt", "w") as fh:
                fh.write(sid)
            return
        except Exception as exc:
            last = str(exc)[:250]
            print("attempt %d failed: %s" % (attempt + 1, last))
            time.sleep(8)
    raise SystemExit("launch failed: " + str(last))


if __name__ == "__main__":
    main()
