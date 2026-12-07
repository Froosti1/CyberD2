#!/usr/bin/env python3
"""Break inside Do()'s view memo and see what e.view(n) returns for a new session."""
import json
import sys
import time

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
SRV = BASE + "/server/aHR0cHM6Ly8xNTguMjU1LjMuMjQyOjg3NzM"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"

EXPRS = [
    "typeof e",
    "typeof e.view",
    "typeof n",
    "(function(){try{return String(n())}catch(x){return 'THROW:'+x.message}})()",
    "(function(){try{var r=e.view(n);return 'RES='+(r===undefined?'undefined':JSON.stringify(Object.keys(r)))}catch(x){return 'THROW:'+x.message}})()",
]


def main():
    sid = sys.argv[1]
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(BASE + "/", wait=8)
        bp = c.call("Debugger.setBreakpointByUrl", {
            "lineNumber": 1488,
            "columnNumber": 100551,
            "urlRegex": "index-x50gLlH2\\.js$",
        })
        print("BP:", json.dumps(bp)[:250])
        c.call("Page.navigate", {"url": "%s/session/%s" % (SRV, sid)})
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
            print("NO PAUSE at view memo")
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
                print("  %-80s => %s" % (expr[:80], str(val)[:400]))
            c.call("Debugger.removeBreakpoint", {"breakpointId": bp["breakpointId"]})
            c.call("Debugger.resume")
        c.pump(8)
        print("BODY:", (c.eval("document.body.innerText") or "")[:400])
        print("ERRORS:")
        for e in c.errors():
            print(" -", (e.get("exception") or e.get("text") or "")[:200])
    finally:
        c.close()


if __name__ == "__main__":
    main()
