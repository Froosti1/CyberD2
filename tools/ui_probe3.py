#!/usr/bin/env python3
"""Stage 2: click "New session" and capture the resulting crash / state."""
import json

from cdp_lib import CDP

PANEL = "https://158.255.3.242:8773/"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(PANEL, wait=12)
        print("BEFORE:", c.eval("location.pathname + location.search"))
        clicked = c.eval("""
            (() => {
              const els = Array.from(document.querySelectorAll('button'));
              const el = els.find(e => (e.getAttribute('aria-label')||'') === 'New session')
                       || els.find(e => (e.innerText||'').trim() === 'New session');
              if (!el) return 'NOT_FOUND';
              el.click();
              return 'CLICKED:' + (el.getAttribute('aria-label') || el.innerText.trim());
            })()
        """)
        print("CLICK:", clicked)
        c.pump(10)
        print("AFTER:", c.eval("location.pathname + location.search"))
        print("BODY:", (c.eval("document.body.innerText") or "")[:1200])
        print("ERRORS:")
        for e in c.errors():
            print(json.dumps(e, ensure_ascii=False)[:1500])
        print("SHOT:", c.screenshot("/home/user/ui_after_new_session.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
