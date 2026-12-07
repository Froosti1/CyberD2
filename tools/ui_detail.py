#!/usr/bin/env python3
"""Open a new draft, then expand the crash dialog and dump its full text."""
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
        c.pump(12)
        info = c.eval("""(() => {
          const all = Array.from(document.querySelectorAll('*'));
          const hit = all.filter(e => (e.textContent||'').trim().startsWith('Error Details'));
          return hit.map(e => ({tag: e.tagName, cls: (e.className||'').toString().slice(0,80),
                                txt: (e.textContent||'').slice(0,200)}));
        })()""")
        print("DETAIL NODES:", info)
        clicked = c.eval("""(() => {
          const all = Array.from(document.querySelectorAll('button,summary,a,div,span'));
          const el = all.find(e => (e.textContent||'').trim() === 'Error Details');
          if (!el) return 'NONE';
          (el.closest('button,summary') || el).click();
          return 'CLICKED ' + el.tagName;
        })()""")
        print("CLICK:", clicked)
        c.pump(3)
        print("ITEMS:", c.eval("document.querySelectorAll('details[open], pre').length"))
        print("TEXT:", (c.eval("document.body.innerText") or "")[:1500].replace("\n", " | "))
        print("PRE:", c.eval("Array.from(document.querySelectorAll('pre')).map(e=>e.innerText).join('\\n---\\n').slice(0,1500)"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
