#!/usr/bin/env python3
"""Open an existing session from the sidebar and record URL + any crash."""
import json
import sys

from cdp_lib import CDP

PANEL = "https://158.255.3.242:8773/"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"
NEEDLE = sys.argv[1] if len(sys.argv) > 1 else "wondertech"


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(PANEL, wait=12)
        res = c.eval("""
            (() => {
              const els = Array.from(document.querySelectorAll('button,a'));
              const el = els.find(e => (e.innerText||'').toLowerCase().includes(%s));
              if (!el) return 'NOT_FOUND';
              el.click();
              return 'CLICKED:' + (el.innerText||'').replace(/\\n/g,' | ').slice(0,80);
            })()
        """ % json.dumps(NEEDLE.lower()))
        print("CLICK:", res)
        c.pump(10)
        print("URL:", c.eval("location.href"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:600])
        print("ERRORS:")
        for e in c.errors():
            print(json.dumps(e, ensure_ascii=False)[:1500])
        print("SHOT:", c.screenshot("/home/user/ui_session_click.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
