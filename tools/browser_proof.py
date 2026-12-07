#!/usr/bin/env python3
"""browser_proof — prove XSS execution in a real headless Chromium via CDP.

Why: http_diff proves reflection in bytes; it does not prove that a browser
parses the payload into an executable handler. This tool loads the URL in
Chromium, inspects the parsed DOM, scrolls to a rendered element that carries
the injected handler, hovers it with a real mouse event, and reports whether a
JS dialog actually fired.

Modes:
  browser_proof.py --selftest
  browser_proof.py --url 'https://host/path?p=payload' --marker onmouseover
                  [--json out.json] [--screenshot shot.png] [--dismiss SEL]

Verdicts:
  dialog_fired            — handler executed in the browser (proof of XSS)
  dom_attribute_injected  — payload parsed as a separate attribute, but no
                            rendered element could be triggered
  not_found               — marker absent from the parsed DOM
"""
import argparse
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

import websocket

CHROME_CANDIDATES = [
    "/opt/chrome/chrome-linux64/chrome",
    "/usr/local/bin/chrome", "/root/bin/chrome", "/usr/bin/google-chrome",
    "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/opt/google/chrome/chrome",
]

DEFAULT_DISMISS = ".cl-dialog,[cl-widget-id],.cookie-consent,.modal,.overlay"


def find_chrome():
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    for name in ("chrome", "chromium", "google-chrome"):
        p = shutil.which(name)
        if p:
            return p
    raise SystemExit("chrome not found")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http_json(url, method="GET"):
    req = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30, max_size=None)
        self.n = 0
        self.events = []

    def send(self, method, params=None):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                self.ws.settimeout(max(1.0, deadline - time.time()))
                msg = json.loads(self.ws.recv())
            except Exception:
                break
            if msg.get("id") == mid:
                return msg
            self.events.append(msg)
        return {}

    def wait_event(self, name, timeout=10):
        for e in self.events:
            if e.get("method") == name:
                self.events.remove(e)
                return e
        end = time.time() + timeout
        while time.time() < end:
            try:
                self.ws.settimeout(max(0.5, end - time.time()))
                msg = json.loads(self.ws.recv())
            except Exception:
                break
            if msg.get("method") == name:
                return msg
            self.events.append(msg)
        return None

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


PROBE_JS = r"""
(() => {
  const marker = %s;
  const out = {count: 0, hits: []};
  for (const el of document.querySelectorAll('*')) {
    let html;
    try { html = el.outerHTML || ''; } catch (e) { continue; }
    if (!html.includes(marker)) continue;
    out.count++;
    if (out.hits.length >= 6) continue;
    const attrs = [];
    for (const at of el.attributes || []) {
      if (at.value && at.value.includes(marker)) attrs.push(at.name);
    }
    const r = el.getBoundingClientRect();
    out.hits.push({tag: el.tagName.toLowerCase(), attrs: attrs,
                   rect: {x: r.x, y: r.y, w: r.width, h: r.height}});
  }
  return JSON.stringify(out);
})()
"""

# pick the first rendered element with a live on* handler carrying the marker,
# scroll it into view, and return its viewport centre
CAND_JS = p = r"""
(() => {
  const marker = %s;
  let best = null;
  for (const el of document.querySelectorAll('*')) {
    const attrs = [...(el.attributes || [])];
    const hit = attrs.some(a => a.name.toLowerCase().startsWith('on') &&
                            (a.name.toLowerCase().includes(marker) || (a.value || '').includes(marker)));
    if (!hit) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    best = el;
    break;
  }
  if (!best) return null;
  best.scrollIntoView({block: 'center', inline: 'center'});
  const r = best.getBoundingClientRect();
  return JSON.stringify({tag: best.tagName.toLowerCase(),
                         attrs: [...best.attributes].map(a => a.name),
                         x: r.x + r.width / 2, y: r.y + r.height / 2});
})()
"""


def evaluate(cdp, expr):
    res = cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                        "awaitPromise": False})
    return (res.get("result") or {}).get("result", {}).get("value")


def run(chrome, url, marker, shot_path, keep, dismiss, timeout=45):
    port = free_port()
    profile = tempfile.mkdtemp(prefix="bproof-")
    args = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
            "--disable-dev-shm-usage", "--hide-scrollbars", "--mute-audio",
            f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
            "--window-size=1440,1200", "about:blank"]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cdp = None
    try:
        version = None
        for _ in range(60):
            try:
                version = http_json(f"http://127.0.0.1:{port}/json/version")
                break
            except Exception:
                time.sleep(0.5)
        if not version:
            return {"verdict": "error", "error": "chrome did not expose CDP"}

        q = urllib.parse.quote(url, safe="")
        try:
            target = http_json(f"http://127.0.0.1:{port}/json/new?{q}", "PUT")
        except Exception:
            target = http_json(f"http://127.0.0.1:{port}/json/new?{q}")

        cdp = CDP(target["webSocketDebuggerUrl"])
        cdp.send("Page.enable")
        cdp.send("Runtime.enable")
        cdp.send("Page.navigate", {"url": url})
        cdp.wait_event("Page.loadEventFired", timeout=timeout)
        time.sleep(1.5)

        removed = 0
        if dismiss:
            raw = evaluate(cdp, f"(() => {{ let n=0; document.querySelectorAll({json.dumps(dismiss)}).forEach(e => {{ e.remove(); n++; }}); return n; }})()")
            removed = raw if isinstance(raw, int) else 0

        raw = evaluate(cdp, PROBE_JS % json.dumps(marker))
        try:
            dom = json.loads(raw or "{}")
        except Exception:
            dom = {"count": 0, "hits": []}

        cand_raw = evaluate(cdp, CAND_JS % json.dumps(marker))
        cand = None
        try:
            cand = json.loads(cand_raw) if cand_raw else None
        except Exception:
            cand = None

        dialog = None
        if cand:
            time.sleep(0.8)
            again = evaluate(cdp, CAND_JS % json.dumps(marker))
            try:
                cand2 = json.loads(again) if again else None
            except Exception:
                cand2 = None
            if cand2:
                cand = cand2
            x, y = cand["x"], cand["y"]
            cdp.send("Input.dispatchMouseEvent",
                     {"type": "mouseMoved", "x": x, "y": y, "button": "none"})
            cdp.send("Input.dispatchMouseEvent",
                     {"type": "mouseMoved", "x": x + 2, "y": y + 1, "button": "none"})
            dialog = cdp.wait_event("Page.javascriptDialogOpening", timeout=6)
            if dialog:
                cdp.send("Page.handleJavaScriptDialog", {"accept": True})

        if shot_path:
            try:
                data = cdp.send("Page.captureScreenshot", {"format": "png"})
                b64 = (data.get("result") or {}).get("data")
                if b64:
                    os.makedirs(os.path.dirname(shot_path) or ".", exist_ok=True)
                    with open(shot_path, "wb") as f:
                        f.write(base64.b64decode(b64))
            except Exception:
                pass

        if dialog:
            verdict = "dialog_fired"
        elif dom.get("count"):
            verdict = "dom_attribute_injected"
        else:
            verdict = "not_found"

        return {"verdict": verdict, "count": dom.get("count", 0),
                "hits": dom.get("hits", []), "candidate": cand,
                "dialogs_removed": removed,
                "dialog": (dialog or {}).get("params", {}),
                "screenshot": shot_path if shot_path and os.path.exists(shot_path) else None}
    finally:
        if cdp:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        if not keep:
            shutil.rmtree(profile, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--marker", default="onmouseover")
    ap.add_argument("--json")
    ap.add_argument("--screenshot")
    ap.add_argument("--dismiss", default=DEFAULT_DISMISS)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    chrome = find_chrome()

    if a.selftest:
        html = ("<html><body style='margin:40px'>"
                "<a id=x href='javascript:void(0)' onmouseover=\"alert('bproof-ok')\" "
                "style='display:inline-block;padding:30px;background:#eee'>hover me</a>"
                "</body></html>")
        url = "data:text/html;charset=utf-8," + urllib.parse.quote(html, safe="")
        res = run(chrome, url, "bproof-ok", None, a.keep, "")
        print(json.dumps(res, ensure_ascii=False)[:600])
        return 0 if res.get("verdict") == "dialog_fired" else 1

    if not a.url:
        raise SystemExit("--url or --selftest required")

    res = run(chrome, a.url, a.marker, a.screenshot, a.keep, a.dismiss)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)

    print(f"verdict={res.get('verdict')} count={res.get('count')} removed={res.get('dialogs_removed')}")
    for h in res.get("hits") or []:
        r = h.get("rect") or {}
        print(f"  <{h.get('tag')}> attrs={h.get('attrs')} rect={r.get('w')}x{r.get('h')}")
    if res.get("candidate"):
        print("candidate:", json.dumps(res["candidate"], ensure_ascii=False))
    if res.get("dialog"):
        print("dialog:", res["dialog"].get("message", "")[:120])
    if res.get("screenshot"):
        print("screenshot:", res["screenshot"])
    return 0 if res.get("verdict") == "dialog_fired" else (2 if res.get("verdict") == "dom_attribute_injected" else 1)


if __name__ == "__main__":
    sys.exit(main())
