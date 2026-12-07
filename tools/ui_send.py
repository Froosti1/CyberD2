#!/usr/bin/env python3
"""Create a session through the real UI: type a prompt, press Send, capture exceptions."""
import json
import time

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"
PROMPT = "ping"


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(BASE + "/", wait=10)
        c.eval("""
          (() => {
            const els = Array.from(document.querySelectorAll('button'));
            const el = els.find(e => (e.getAttribute('aria-label')||'') === 'New session');
            if (el) el.click();
            return !!el;
          })()
        """)
        c.pump(5)
        print("DRAFT URL:", c.eval("location.href"))
        typed = c.eval("""
          (() => {
            const ed = document.querySelector('[contenteditable="true"]');
            if (!ed) return 'NO_EDITOR';
            ed.focus();
            document.execCommand('insertText', false, %s);
            return 'TYPED:' + ed.innerText.slice(0,40);
          })()
        """ % json.dumps(PROMPT))
        print("TYPE:", typed)
        c.call("Debugger.setPauseOnExceptions", {"state": "all"})
        c.send("Runtime.evaluate", {
            "expression": """
              (() => {
                const b = Array.from(document.querySelectorAll('button'))
                  .find(e => (e.getAttribute('aria-label')||'') === 'Send');
                if (!b) return 'NO_SEND';
                b.click();
                return 'SENT';
              })()
            """,
            "returnByValue": True,
        })
        print("SEND: sent")
        seen = []
        end = time.time() + 45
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
                    frames = p.get("callFrames") or []
                    sig = desc[:120]
                    if sig not in [x[0] for x in seen]:
                        seen.append((sig, [(f.get("functionName"), f.get("location", {}).get("lineNumber"),
                                            f.get("location", {}).get("columnNumber")) for f in frames[:5]]))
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
        c.pump(5)
        print("URL:", c.eval("location.href"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:800].replace("\n", " | "))
        print("EXCEPTIONS:")
        for sig, frames in seen[:10]:
            print(" -", sig.replace("\n", " "))
            for fn, ln, col in frames:
                print("     at", fn, ln, col)
        print("SHOT:", c.screenshot("/home/user/ui_send.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
