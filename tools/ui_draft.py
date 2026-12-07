#!/usr/bin/env python3
"""Open the new-session draft page and list its input controls."""
import json

from cdp_lib import CDP

BASE = "https://158.255.3.242:8773"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"


def main():
    c = CDP(port=9222)
    try:
        c.basic_auth(USER, PASS)
        c.navigate(BASE + "/", wait=10)
        c.eval("""
          (() => {
            const els = Array.from(document.querySelectorAll('button'));
            const el = els.find(e => (e.getAttribute('aria-label')||'') === 'New session')
                     || els.find(e => (e.innerText||'').trim() === 'New session');
            if (el) el.click();
            return !!el;
          })()
        """)
        c.pump(5)
        print("URL:", c.eval("location.href"))
        info = c.eval("""(() => {
          const eds = [...document.querySelectorAll('textarea,[contenteditable="true"],input[type="text"]')]
            .map(e => ({tag:e.tagName, ph:e.getAttribute('placeholder')||e.getAttribute('data-placeholder')||'',
                        cls:(e.className||'').toString().slice(0,60)}));
          const btns = [...document.querySelectorAll('button')]
            .map(e => ({aria:e.getAttribute('aria-label'), txt:(e.innerText||'').trim().slice(0,40),
                        title:e.getAttribute('title')}))
            .filter(x=>x.aria||x.txt).slice(0,30);
          return {eds, btns};
        })()""")
        print(json.dumps(info, ensure_ascii=False, indent=1)[:2500])
        print("SHOT:", c.screenshot("/home/user/ui_draft.png"))
    finally:
        c.close()


if __name__ == "__main__":
    main()
