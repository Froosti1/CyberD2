#!/usr/bin/env python3
"""Open a session URL directly and report rendering result + JS exceptions."""
import json
import sys
import time

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
SRV = BASE + "/server/aHR0cHM6Ly8xNTguMjU1LjMuMjQyOjg3NzM"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    sid = sys.argv[1] if len(sys.argv) > 1 else "ses_e1cdc499fffe0b6owhskZdfz0p"
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.call("Debugger.setPauseOnExceptions", {"state": "all"})
        c.call("Page.navigate", {"url": "%s/session/%s" % (SRV, sid)})
        seen = []
        end = time.time() + 25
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
                    top = (p.get("callFrames") or [{}])[0]
                    if desc not in [x[0] for x in seen]:
                        seen.append((desc, top.get("functionName"),
                                     top.get("location", {})))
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
        print("BODY:", (c.eval("document.body.innerText") or "")[:700])
        print("EXCEPTIONS:")
        for d, fn, loc in seen[:10]:
            print(" -", d.replace("\n", " ")[:220], "| at", fn, loc)
        print("SHOT:", c.screenshot("/home/user/ui_direct_session.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
