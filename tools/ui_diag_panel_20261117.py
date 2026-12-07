#!/usr/bin/env python3
"""Diagnose why the panel page renders empty: JS resources, statuses, engine version."""
import base64
import json
import shutil
import subprocess
import time
import urllib.request

import websocket

CHROME = "/home/acunetix/.acunetix/v_200217097/scanner/chromium/chrome"
PROFILE = "/tmp/cdp-diag-%d" % int(time.time())
PORT = 9223
PANEL = "https://127.0.0.1:8773/"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()

events = []
_id = [0]


def http(path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path), timeout=10) as r:
        return json.loads(r.read().decode())


proc = subprocess.Popen(
    [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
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


def js(expr):
    r = send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
    try:
        return r["result"]["result"].get("value")
    except Exception:
        return None


try:
    print("browser:", version["Browser"], "| v8:", version.get("V8-Version"))
    send("Runtime.enable")
    send("Log.enable")
    send("Page.enable")
    send("Network.enable")
    send("Network.setExtraHTTPHeaders", {"headers": {"Authorization": AUTH}})
    send("Page.navigate", {"url": PANEL}, timeout=45)
    drain(10)

    responses = {}
    for e in events:
        if e.get("method") == "Network.responseReceived":
            p = e["params"]["response"]
            if "/assets/" in p["url"] or p["url"].rstrip("/") == PANEL.rstrip("/"):
                responses[p["url"].rsplit("/", 1)[-1]] = p["status"]
    print("resources:", json.dumps(responses, ensure_ascii=False)[:700])
    for e in events:
        if e.get("method") == "Network.loadingFailed":
            print("  LOADFAIL:", e["params"].get("errorText"), "|", e["params"].get("type"))
    print("body_html:", (js("document.body.innerHTML") or "")[:300].replace("\n", " "))
    print("scripts:", js("([...document.scripts].map(s=>s.src.split('/').pop()))"))
    print("root_children:", js("(document.getElementById('root')||{}).childElementCount"))
    errs = [e for e in events if e.get("method") == "Runtime.exceptionThrown"]
    for e in errs[:6]:
        d = e["params"].get("exceptionDetails", {})
        print("  EXC:", (d.get("exception", {}).get("description") or d.get("text") or "")[:250],
              "| line", d.get("lineNumber"), "col", d.get("columnNumber"))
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
