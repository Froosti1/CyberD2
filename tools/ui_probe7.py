#!/usr/bin/env python3
"""Pause on every exception, keep the one that says reading 'review', inspect its frame."""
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
    "(function(){try{return String(n)}catch(e){return 'THROW: '+e.message}})()",
    "(function(){try{return typeof t.view}catch(e){return 'THROW: '+e.message}})()",
]


def describe(paused):
    d = paused.get("data", {}) or {}
    desc = d.get("description") or d.get("value") or ""
    return str(desc)


def main():
    c = CDP(port=9222)
    hits = 0
    try:
        c.basic_auth(USER, PASS)
        c.navigate(PANEL, wait=12)
        c.call("Debugger.setPauseOnExceptions", {"state": "all"})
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
        print("CLICK sent; watching exceptions")
        target = None
        end = time.time() + 60
        while time.time() < end:
            c.ws.settimeout(1.0)
            try:
                msg = json.loads(c.ws.recv())
            except Exception:
                continue
            if msg.get("method") != "Debugger.paused":
                c.events.append(msg)
                continue
            p = msg["params"]
            reason = p.get("reason")
            frames = p.get("callFrames", [])
            top = frames[0] if frames else {}
            if reason == "exception":
                hits += 1
                text = describe(p)
                print("EXC#%d %s @ %s %s" % (hits, text[:120],
                                             top.get("functionName"), top.get("location", {}).get("columnNumber")))
                if "review" in text:
                    target = p
                    break
            c.call("Debugger.resume")
        if not target:
            print("NO MATCHING EXCEPTION")
        else:
            frames = target.get("callFrames", [])
            print("MATCHED:", describe(target)[:300])
            for idx, fr in enumerate(frames[:8]):
                print("  frame%d %s @ %s:%s" % (idx, fr.get("functionName"),
                                                fr.get("url", "")[-40:],
                                                fr.get("location", {}).get("columnNumber")))
            fid = frames[0]["callFrameId"]
            for expr in EXPRS:
                r = c.call("Debugger.evaluateOnCallFrame", {
                    "callFrameId": fid, "expression": expr,
                    "returnByValue": True, "silent": True})
                val = r.get("result", {}).get("value")
                if "exceptionDetails" in r:
                    val = "EVAL_EXC: " + str(r["exceptionDetails"].get("text"))[:150]
                print("  %-88s => %s" % (expr[:88], str(val)[:400]))
        c.call("Debugger.setPauseOnExceptions", {"state": "none"})
        c.call("Debugger.resume")
        c.pump(4)
        print("URL:", c.eval("location.href"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:500])
    finally:
        c.close()


if __name__ == "__main__":
    main()
