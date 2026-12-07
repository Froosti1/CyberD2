#!/usr/bin/env python3
"""Open a new draft session with the exception probe armed from the start."""
import json
import time

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    c = CDP(port=9222)
    seen = []
    try:
        c.basic_auth(USER, PASS)
        c.call("Debugger.setPauseOnExceptions", {"state": "all"})
        c.navigate(BASE + "/", wait=10)
        c.send("Runtime.evaluate", {"expression": """
          (() => {
            const el = Array.from(document.querySelectorAll('button'))
              .find(e => (e.getAttribute('aria-label')||'') === 'New session');
            if (el) el.click();
            return !!el;
          })()
        """, "returnByValue": True})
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
                    frames = [(f.get("functionName"), f.get("location", {}).get("lineNumber"),
                               f.get("location", {}).get("columnNumber")) for f in (p.get("callFrames") or [])[:6]]
                    if desc[:100] not in [x[0] for x in seen]:
                        seen.append((desc[:100], frames))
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
        print("BODY:", (c.eval("document.body.innerText") or "")[:300].replace("\n", " | "))
        print("EDITORS:", c.eval("document.querySelectorAll('[contenteditable=\"true\"]').length"))
        print("EXCEPTIONS:")
        for desc, frames in seen:
            print(" -", desc)
            for fn, ln, col in frames:
                print("     at", fn, ln, col)
    finally:
        c.close()


if __name__ == "__main__":
    main()
