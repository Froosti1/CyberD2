#!/usr/bin/env python3
"""Load the panel in a modern headless Chrome, click "New session", report JS errors."""
import base64
import json
import os
import shutil
import subprocess
import time
import urllib.request

import websocket

CHROME = "/opt/chs/chrome-headless-shell-linux64/chrome-headless-shell"
PROFILE = "/tmp/cdp-ui2-%d" % int(time.time())
PORT = 9224
PANEL = "https://127.0.0.1:8773/"
SHOT = "/root/engagements/wondertech.ua/evidence/panel-new-session-20261117.png"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()

events = []
_id = [0]


def http(path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path), timeout=10) as r:
        return json.loads(r.read().decode())


proc = subprocess.Popen(
    [CHROME, "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
     "--ignore-certificate-errors", "--remote-allow-origins=*", "--window-size=1440,900",
     "--remote-debugging-port=%d" % PORT, "--user-data-dir=" + PROFILE, "about:blank"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(60):
    try:
        version = http("/json/version")
        break
    except Exception:
        time.sleep(0.5)
else:
    proc.kill()
    raise SystemExit("no debugging port")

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
    print("browser:", version["Browser"])
    send("Runtime.enable")
    send("Log.enable")
    send("Page.enable")
    send("Network.enable")
    send("Network.setExtraHTTPHeaders", {"headers": {"Authorization": AUTH}})
    send("Page.navigate", {"url": PANEL}, timeout=45)
    drain(9)
    print("title:", js("document.title"))
    print("buttons:", js("document.querySelectorAll('button').length"))
    print("projects:", js("([...document.querySelectorAll('[data-component=home-project-row]')]"
                          ".map(e=>(e.textContent||'').trim().slice(0,40)).slice(0,4))"))
    print("banner:", js("(document.body.innerText.match(/(Settings context|Something went wrong)/)||['none'])[0]"))

    print("click:", js("""(() => {
        const b = document.querySelector('[data-action="home-project-new-session"]')
               || [...document.querySelectorAll('button')].find(e=>/new session/i.test(e.getAttribute('aria-label')||''));
        if (!b) return 'not-found';
        b.click();
        return 'clicked';
    })()"""))
    drain(8)
    print("url_after:", js("location.href"))
    print("composer:", js("document.querySelectorAll('textarea,[contenteditable=true]').length"))
    print("banner_after:", js("(document.body.innerText.match(/(Settings context|Something went wrong|Cannot read propert[^\\n]*)/)||['none'])[0]"))
    print("body_head:", (js("document.body.innerText") or "")[:220].replace("\n", " | "))

    shot = send("Page.captureScreenshot", {"format": "png"})
    data = (shot or {}).get("result", {}).get("data")
    if data:
        os.makedirs(os.path.dirname(SHOT), exist_ok=True)
        with open(SHOT, "wb") as fh:
            fh.write(base64.b64decode(data))
        print("screenshot:", SHOT, os.path.getsize(SHOT))

    page_errors = [e for e in events if e.get("method") == "Runtime.exceptionThrown"]
    print("page_errors:", len(page_errors))
    for e in page_errors[:6]:
        d = e["params"].get("exceptionDetails", {})
        print("  EXC:", (d.get("exception", {}).get("description") or d.get("text") or "").splitlines()[0][:200])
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
