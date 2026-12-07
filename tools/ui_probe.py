#!/usr/bin/env python3
"""Load the CyberStrike panel and report page state, console errors and visible controls."""
import json
import sys

from playwright.sync_api import sync_playwright

PANEL = "https://158.255.3.242:8773/"
USER = "cyberstrike"
PASS = "Kx9#pQ2!vLm7$Rt4"

logs = []
errors = []


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/chromium",
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--ignore-certificate-errors",
            ],
        )
        ctx = browser.new_context(
            ignore_https_errors=True,
            http_credentials={"username": USER, "password": PASS},
            viewport={"width": 1600, "height": 1000},
        )
        page = ctx.new_page()
        page.on("console", lambda m: logs.append({"type": m.type, "text": m.text[:400]}))
        page.on("pageerror", lambda e: errors.append(str(e)[:1200]))
        page.goto(PANEL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(9000)
        print("URL:", page.url)
        print("TITLE:", page.title())
        body = page.inner_text("body")[:2500]
        print("---- BODY TEXT ----")
        print(body)
        print("---- BUTTONS/LINKS ----")
        items = page.evaluate(
            """() => Array.from(document.querySelectorAll('button,a,[role=button]'))
                .map((el, i) => ({i, tag: el.tagName, txt: (el.innerText||'').trim().slice(0,60),
                                  aria: el.getAttribute('aria-label'), title: el.getAttribute('title')}))
                .filter(x => x.txt || x.aria || x.title).slice(0, 60)"""
        )
        for it in items:
            print(it)
        page.screenshot(path="/home/user/ui_probe.png", full_page=False)
        print("---- CONSOLE ----")
        for c in logs[-40:]:
            print(c)
        print("---- PAGE ERRORS ----")
        for e in errors:
            print(e)
        browser.close()


def console_logs_tail():
    return []


if __name__ == "__main__":
    main()
