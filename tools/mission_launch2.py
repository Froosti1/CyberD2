#!/usr/bin/env python3
"""Create a session and submit a mission prompt with an explicit provider/model."""
import json
import sys
import time
import urllib.parse
import urllib.request

import psh2

DIRECTORY = "/root/engagements/wondertech.ua"


def call(path, payload, timeout=90):
    req = urllib.request.Request(
        psh2.PANEL + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + psh2.TOKEN})
    with urllib.request.urlopen(req, timeout=timeout, context=psh2.CTX) as resp:
        body = resp.read().decode()
        return resp.status, (json.loads(body) if body.strip() else {})


def main():
    prompt_path = sys.argv[1]
    provider, model = sys.argv[2].split("/", 1)
    title = sys.argv[3] if len(sys.argv) > 3 else "Wondertech hybrid mission"
    prompt = open(prompt_path, encoding="utf-8").read()
    q = "?directory=" + urllib.parse.quote(DIRECTORY, safe="")

    for attempt in range(4):
        try:
            status, created = call("/session" + q, {"title": title, "agent": "cyberstrike"})
            sid = created.get("id")
            if not sid:
                raise RuntimeError("no session id: %s" % json.dumps(created)[:200])
            print("SESSION:", sid)
            status, _ = call("/session/%s/prompt_async%s" % (sid, q), {
                "model": {"providerID": provider, "modelID": model},
                "agent": "cyberstrike",
                "parts": [{"type": "text", "text": prompt}],
            })
            print("PROMPT_ASYNC: http", status)
            with open("/root/mission_session_id.txt", "w") as fh:
                fh.write(sid)
            return
        except Exception as exc:
            print("attempt %d failed: %s" % (attempt + 1, str(exc)[:220]))
            time.sleep(8)
    raise SystemExit("launch failed")


if __name__ == "__main__":
    main()
