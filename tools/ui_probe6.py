#!/usr/bin/env python3
"""Break at the session-view crash and inspect the minified locals."""
import json
import time

from cdp_lib import CDP

PANEL = "https://158.255.3.242:8773/"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"
NEEDLE = "07:45"

EXPRS = [
    "typeof I",
    "(function(){try{return JSON.stringify(I())}catch(e){return 'THROW: '+e.message}})()",
    "typeof t",
    "(function(){try{return typeof t.view}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{return JSON.stringify(Object.keys(t))}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{var d=Do();return JSON.stringify({keys:Object.keys(d),view:typeof d.view})}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{return String(n)}catch(e){return 'THROW: '+e.message}})()",
]


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(PANEL, wait=12)
        bp = c.call("Debugger.setBreakpointByUrl", {
            "lineNumber": 1517,
            "columnNumber": 23097,
            "urlRegex": "index-x50gLlH2\\.js$",
        })
        print("BREAKPOINT:", json.dumps(bp)[:200])
        c.send("Runtime.evaluate", {
            "expression": """
            (() => {
              const els = Array.from(document.querySelectorAll('button,a'));
              const el = els.find(e => (e.innerText||'').includes(%s));
              if (!el) return 'NOT_FOUND';
              el.click();
              return 'CLICKED';
            })()
        """ % json.dumps(NEEDLE),
            "returnByValue": True,
        })
        print("CLICK: sent")
        paused = None
        end = time.time() + 40
        while time.time() < end:
            c.ws.settimeout(1.0)
            try:
                msg = json.loads(c.ws.recv())
            except Exception:
                continue
            if msg.get("method") == "Debugger.paused":
                paused = msg["params"]
                break
            c.events.append(msg)
        if not paused:
            print("NO PAUSE")
        else:
            frames = paused.get("callFrames", [])
            print("PAUSED:", frames[0].get("functionName"), frames[0].get("location"))
            fid = frames[0]["callFrameId"]
            for expr in EXPRS:
                r = c.call("Debugger.evaluateOnCallFrame", {
                    "callFrameId": fid, "expression": expr,
                    "returnByValue": True, "silent": True})
                val = r.get("result", {}).get("value")
                if "exceptionDetails" in r:
                    val = "EVAL_EXC: " + str(r["exceptionDetails"].get("text"))[:150]
                print("  %-90s => %s" % (expr[:90], str(val)[:500]))
            c.call("Debugger.removeBreakpoint", {"breakpointId": bp["breakpointId"]})
            c.call("Debugger.resume")
        c.pump(5)
        print("URL:", c.eval("location.href"))
        # open the error details panel if present
        detail = c.eval("""
            (() => {
              const els = Array.from(document.querySelectorAll('button,a,[role=button]'));
              const el = els.find(e => /error details/i.test(e.innerText||''));
              if (!el) return 'NO_DETAILS_BUTTON';
              el.click();
              return 'DETAILS_OPENED';
            })()
        """)
        print("DETAILS:", detail)
        c.pump(3)
        print("BODY:", (c.eval("document.body.innerText") or "")[:2500])
        print("ERRORS:")
        for e in c.errors():
            print(json.dumps(e, ensure_ascii=False)[:1500])
        print("SHOT:", c.screenshot("/home/user/ui_crash_details.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
