#!/usr/bin/env python3
"""Load the CyberStrike panel headless, click "New session", report JS errors."""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

import websocket

CHROME = "/home/acunetix/.acunetix/v_200217097/scanner/chromium/chrome"
PROFILE = "/tmp/cdp-ui-check-%d" % int(time.time())
PORT = 9222
PANEL = "https://127.0.0.1:8773/"
SHOT = "/root/engagements/wondertech.ua/evidence/panel-new-session-20261117.png"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()

events = []
_id = [0]


def http(path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path), timeout=10) as r:
        return json.loads(r.read().decode())


def start():
    args = [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
            "--ignore-certificate-errors", "--remote-allow-origins=*",
            "--window-size=1440,900", "--remote-debugging-port=%d" % PORT,
            "--user-data-dir=" + PROFILE, "about:blank"]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        try:
            http("/json/version")
            return proc
        except Exception:
            time.sleep(0.5)
    proc.kill()
    raise SystemExit("chrome did not open the debugging port")


proc = start()
time.sleep(1)
page = next(t for t in http("/json/list") if t.get("type") == "page")
ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=25, suppress_origin=True)


def send(method, params=None, timeout=30):
    _id[0] += 1
    mid = _id[0]
    ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
    end = time.time() + timeout
    while time.time() < end:
        ws.settimeout(max(0.5, end - time.time()))
        try:
            msg = json.loads(ws.recv())
        except Exception:
            break
        if msg.get("id") == mid:
            return msg
        if "method" in msg:
            events.append(msg)
    return None


def drain(seconds):
    end = time.time() + seconds
    while time.time() < end:
        ws.settimeout(max(0.2, end - time.time()))
        try:
            msg = json.loads(ws.recv())
        except Exception:
            continue
        if "method" in msg:
            events.append(msg)


def js(expr, timeout=30):
    r = send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True},
             timeout=timeout)
    try:
        return r["result"]["result"].get("value")
    except Exception:
        return None


try:
    send("Runtime.enable")
    send("Log.enable")
    send("Page.enable")
    send("Network.enable")
    send("Network.setExtraHTTPHeaders", {"headers": {"Authorization": AUTH}})
    send("Page.navigate", {"url": PANEL}, timeout=45)
    drain(9)
    print("url:", js("location.href"))
    print("title:", js("document.title"))
    print("banner:", js("(document.body.innerText.match(/Settings context[^\\n]*/)||['none'])[0]"))
    buttons = js("([...document.querySelectorAll('button,a,[role=button]')]"
                 ".map(e=>(e.textContent||'').trim()).filter(Boolean).slice(0,25))")
    print("buttons:", buttons)
    clicked = js("(() => { const b=[...document.querySelectorAll('button,a,[role=button]')]"
                 ".find(e=>/new session|новая сессия/i.test((e.textContent||'')+' '+(e.getAttribute('aria-label')||'')));"
                 " if(!b) return 'not-found'; b.click(); return 'clicked:'+((b.textContent||'').trim().slice(0,30)); })()",
                 timeout=20)
    print("click:", clicked)
    drain(7)
    print("url_after:", js("location.href"))
    print("title_after:", js("document.title"))
    print("banner_after:", js("(document.body.innerText.match(/(Settings context|Something went wrong|Cannot read propert)[^\\n]*/)||['none'])[0]"))
    print("editors:", js("document.querySelectorAll('textarea,[contenteditable=true]').length"))

    shot = send("Page.captureScreenshot", {"format": "png"})
    data = shot.get("result", {}).get("data") if shot else None
    if data:
        os.makedirs(os.path.dirname(SHOT), exist_ok=True)
        with open(SHOT, "wb") as fh:
            fh.write(base64.b64decode(data))
        print("screenshot:", SHOT, os.path.getsize(SHOT))

    errs = [e for e in events if e.get("method") in ("Runtime.exceptionThrown", "Log.entryAdded")]
    print("error_events:", len(errs))
    for e in errs[:5]:
        p = e.get("params", {})
        if e["method"] == "Runtime.exceptionThrown":
            d = p.get("exceptionDetails", {})
            print("  EXC:", (d.get("exception", {}).get("description") or d.get("text") or "")[:200])
        else:
            entry = p.get("entry", {})
            print("  LOG:", entry.get("level"), (entry.get("text") or "")[:180])
    page_errors = [e for e in events if e.get("method") == "Runtime.exceptionThrown"]
    print("RESULT:", "OK" if not page_errors else "JS_EXCEPTIONS")
finally:
    try:
        ws.close()
    except Exception:
        pass
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
