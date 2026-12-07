#!/usr/bin/env python3
"""Stage 3: open a freshly created session and break exactly at the crash site."""
import json
import sys
import time

from cdp_lib import CDP

PANEL = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"
SID = sys.argv[1] if len(sys.argv) > 1 else "ses_e17889995ffeSGpUEhyxVcZCx7"

EXPRS = [
    "typeof I",
    "(function(){try{return JSON.stringify(I())}catch(e){return 'THROW: '+e.message}})()",
    "typeof t",
    "(function(){try{return typeof t.view}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{return JSON.stringify(Object.keys(t))}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{return JSON.stringify(Do())}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{return String(n)}catch(e){return 'THROW: '+e.message}})()",
]


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(PANEL, wait=10)
        bp = c.call("Debugger.setBreakpointByUrl", {
            "lineNumber": 1517,
            "columnNumber": 23097,
            "urlRegex": "index-x50gLlH2\\.js$",
        })
        print("BREAKPOINT:", json.dumps(bp)[:300])
        c.call("Page.navigate", {"url": "%s/session/%s" % (PANEL, SID)})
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
            print("NO PAUSE — no crash at that point")
        else:
            frames = paused.get("callFrames", [])
            print("PAUSED at:", frames[0].get("functionName"), frames[0].get("location"))
            print("REASON:", paused.get("reason"), "| data:", json.dumps(paused.get("data", {}))[:300])
            fid = frames[0]["callFrameId"]
            for expr in EXPRS:
                r = c.call("Debugger.evaluateOnCallFrame", {
                    "callFrameId": fid,
                    "expression": expr,
                    "returnByValue": True,
                    "silent": True,
                })
                val = r.get("result", {}).get("value")
                if "exceptionDetails" in r:
                    val = "EVAL_EXC: " + str(r["exceptionDetails"].get("text"))[:200]
                print("  %-70s => %s" % (expr, str(val)[:400]))
            c.call("Debugger.removeBreakpoint", {"breakpointId": bp["breakpointId"]})
            c.call("Debugger.resume")
        c.pump(6)
        print("URL:", c.eval("location.pathname + location.search"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:800])
        print("ERRORS:")
        for e in c.errors():
            print(json.dumps(e, ensure_ascii=False)[:1200])
        print("SHOT:", c.screenshot("/home/user/ui_session_break.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
