#!/usr/bin/env python3
"""Stage 1: open the panel with Basic auth and describe what renders."""
import json
import sys

from cdp_lib import CDP

PANEL = "https://158.255.3.242:8773/"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(PANEL, wait=12)
        print("URL:", c.eval("location.href"))
        print("TITLE:", c.eval("document.title"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:2000])
        items = c.eval("""
            Array.from(document.querySelectorAll('button,a,[role=button]'))
              .map((el,i)=>({i, tag:el.tagName, txt:(el.innerText||'').trim().slice(0,60),
                             aria:el.getAttribute('aria-label'), title:el.getAttribute('title'),
                             href:el.getAttribute('href')}))
              .filter(x=>x.txt||x.aria||x.title).slice(0,60)
        """)
        print("CONTROLS:")
        print(json.dumps(items, ensure_ascii=False, indent=1)[:4000])
        print("ERRORS:")
        print(json.dumps(c.errors(), ensure_ascii=False, indent=1)[:4000])
        path = c.screenshot("/home/user/ui_probe2.png")
        print("SHOT:", path)
    finally:
        c.close()


if __name__ == "__main__":
    main()
