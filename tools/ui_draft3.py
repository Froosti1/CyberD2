#!/usr/bin/env python3
"""Minimal check: open draft page, wait, report URL/editor/send button and body."""
import time

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(BASE + "/", wait=10)
        c.eval("""(() => {
          const el = Array.from(document.querySelectorAll('button'))
            .find(e => (e.getAttribute('aria-label')||'') === 'New session');
          if (el) el.click(); return !!el; })()""")
        c.pump(15)
        print("URL:", c.eval("location.href"))
        print("EDITORS:", c.eval("document.querySelectorAll('[contenteditable=\"true\"]').length"))
        print("SEND:", c.eval("!!Array.from(document.querySelectorAll('button')).find(e=>e.getAttribute('aria-label')==='Send')"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:200].replace("\n", " | "))
        print("ERRORS:", len(c.errors()))
        for e in c.errors()[:3]:
            print("  ", (e.get("exception") or "")[:200])
    finally:
        c.close()


if __name__ == "__main__":
    main()
