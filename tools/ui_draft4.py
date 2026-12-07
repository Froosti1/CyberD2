#!/usr/bin/env python3
"""Navigate straight to the draft page with exception pausing armed, and dump the throw."""
import json
import sys
import time

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else BASE + "/new-session?draftId=b9090421-aa00-471e-8570-eda129cdf94f"
    c = CDP(port=9222)
    seen = []
    try:
        c.basic_auth(USER, PASS)
        c.navigate(BASE + "/", wait=8)
        c.call("Debugger.setPauseOnExceptions", {"state": "all"})
        c.call("Page.navigate", {"url": url})
        end = time.time() + 30
        while time.time() < end:
            c.ws.settimeout(1.0)
            try:
                msg = json.loads(c.ws.recv())
            except Exception:
                continue
            if msg.get("method") == "Debugger.paused":
                p = msg["params"]
                if p.get("reason") == "exception":
                    d = p.get("data", {}) or {}
                    desc = str(d.get("description") or d.get("value") or "")
                    frames = [(f.get("functionName"), f.get("url", "")[-30:],
                               f.get("location", {}).get("lineNumber"),
                               f.get("location", {}).get("columnNumber"))
                              for f in (p.get("callFrames") or [])[:8]]
                    if desc[:120] not in [x[0] for x in seen]:
                        seen.append((desc[:120], frames))
                try:
                    c.call("Debugger.resume")
                except Exception:
                    pass
            else:
                c.events.append(msg)
        c.call("Debugger.setPauseOnExceptions", {"state": "none"})
        try:
            c.call("Debugger.resume")
        except Exception:
            pass
        c.pump(3)
        print("URL:", c.eval("location.href"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:160].replace("\n", " | "))
        print("EXCEPTIONS:")
        for desc, frames in seen[:6]:
            print(" -", desc)
            for fn, u, ln, col in frames:
                print("     at", fn, u, ln, col)
    finally:
        c.close()


if __name__ == "__main__":
    main()
