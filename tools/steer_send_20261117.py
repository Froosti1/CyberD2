#!/usr/bin/env python3
"""Send an operator correction to the running mission session."""
import json
import sys
import time
import urllib.parse
import urllib.request

import psh2

SID = "ses_e173be4d0ffei2vmRWaebsjzVs"
DIRECTORY = "/root/engagements/wondertech.ua"


def main():
    text = open(sys.argv[1], encoding="utf-8").read()
    q = "?directory=" + urllib.parse.quote(DIRECTORY, safe="")
    payload = {
        "model": {"providerID": "ollama", "modelID": "qwen-cyber-27b:latest"},
        "agent": "cyberstrike",
        "parts": [{"type": "text", "text": text}],
    }
    req = urllib.request.Request(
        psh2.PANEL + "/session/%s/prompt_async%s" % (SID, q),
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + psh2.TOKEN})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90, context=psh2.CTX) as resp:
                print("STEER: http", resp.status)
            return
        except Exception as exc:
            print("attempt %d: %s" % (attempt + 1, str(exc)[:200]))
            time.sleep(8)


if __name__ == "__main__":
    main()
