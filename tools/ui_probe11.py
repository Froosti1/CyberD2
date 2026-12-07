#!/usr/bin/env python3
"""Click "New session" with a real mouse event while pausing on exceptions."""
import json

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    c = CDP(port=9222)
    seen = []
    try:
        c.basic_auth(USER, PASS)
        c.navigate(BASE + "/", wait=10)
        pos = c.eval("""(() => {
            const el = Array.from(document.querySelectorAll('button'))
              .find(e => (e.getAttribute('aria-label')||'') === 'New session');
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return {x: r.left + r.width/2, y: r.top + r.height/2};
        })()""")
        print("POS:", pos)
        if not pos:
            return
        c.call("Debugger.setPauseOnExceptions", {"state": "all"})
        for ev in ("mousePressed", "mouseReleased"):
            c.send("Input.dispatchMouseEvent", {
                "type": ev, "x": pos["x"], "y": pos["y"],
                "button": "left", "clickCount": 1})
        import time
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
                    frames = [(f.get("functionName"), f.get("url", "")[-22:],
                               f.get("location", {}).get("lineNumber"),
                               f.get("location", {}).get("columnNumber"))
                              for f in (p.get("callFrames") or [])[:8]]
                    if desc[:110] not in [x[0] for x in seen]:
                        seen.append((desc[:110], frames))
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
        print("EDITORS:", c.eval("document.querySelectorAll('[contenteditable=\"true\"]').length"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:130].replace("\n", " | "))
        print("EXCEPTIONS:")
        for desc, frames in seen[:8]:
            print(" -", desc)
            for fn, u, ln, col in frames:
                print("     at", fn, u, ln, col)
    finally:
        c.close()


if __name__ == "__main__":
    main()
