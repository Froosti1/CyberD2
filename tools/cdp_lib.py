#!/usr/bin/env python3
"""Minimal Chrome DevTools Protocol driver used for panel diagnostics."""
import base64
import json
import os
import shutil
import subprocess
import time
import urllib.request

import websocket

CHROME = "/usr/bin/chromium"
PROFILE = "/tmp/cdp-profile"


class CDP:
    def __init__(self, port=9222, url="about:blank"):
        self.port = port
        self.proc = None
        self.ws = None
        self.next_id = 0
        self.events = []
        self._start(url)

    # ---------- transport ----------
    def _start(self, url):
        subprocess.run(["pkill", "-f", "remote-debugging-port=%d" % self.port],
                       capture_output=True)
        shutil.rmtree(PROFILE, ignore_errors=True)
        self.proc = subprocess.Popen(
            [
                CHROME,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--ignore-certificate-errors",
                "--remote-allow-origins=*",
                "--remote-debugging-port=%d" % self.port,
                "--user-data-dir=" + PROFILE,
                "--window-size=1600,1000",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        ver = None
        for _ in range(60):
            try:
                ver = json.load(urllib.request.urlopen(
                    "http://127.0.0.1:%d/json/version" % self.port, timeout=2))
                break
            except Exception:
                time.sleep(0.5)
        if not ver:
            raise RuntimeError("chromium devtools endpoint did not start")
        # open a fresh tab
        req = urllib.request.Request(
            "http://127.0.0.1:%d/json/new?about:blank" % self.port, method="PUT")
        tab = json.load(urllib.request.urlopen(req, timeout=5))
        self.ws = websocket.create_connection(
            tab["webSocketDebuggerUrl"], timeout=60,
            max_size=64 * 1024 * 1024)
        for domain in ("Page", "Runtime", "Log", "Network", "Debugger"):
            self.call(domain + ".enable")

    def call(self, method, params=None, timeout=90):
        self.next_id += 1
        mid = self.next_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.ws.settimeout(max(1, deadline - time.time()))
            try:
                msg = json.loads(self.ws.recv())
            except websocket.WebSocketTimeoutException:
                raise TimeoutError("CDP timeout on %s" % method)
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError("%s: %s" % (method, msg["error"]))
                return msg.get("result", {})
            self.events.append(msg)
        raise TimeoutError("CDP timeout on %s" % method)

    def send(self, method, params=None):
        """Send a command without waiting for its reply (needed when it may pause JS)."""
        self.next_id += 1
        mid = self.next_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        return mid

    # ---------- events ----------
    def pump(self, seconds=2.0):
        end = time.time() + seconds
        while time.time() < end:
            self.ws.settimeout(max(0.05, min(0.5, end - time.time())))
            try:
                self.events.append(json.loads(self.ws.recv()))
            except websocket.WebSocketTimeoutException:
                pass
            except Exception:
                break

    def wait_for(self, method, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            for i, ev in enumerate(self.events):
                if ev.get("method") == method:
                    self.events.pop(i)
                    return ev["params"]
            self.ws.settimeout(max(0.1, min(1.0, end - time.time())))
            try:
                self.events.append(json.loads(self.ws.recv()))
            except websocket.WebSocketTimeoutException:
                pass
        return None

    # ---------- helpers ----------
    def eval(self, expression, timeout=60):
        r = self.call("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": True,
            "timeout": int(timeout * 1000),
        }, timeout=timeout)
        if "exceptionDetails" in r:
            return {"__exception": r["exceptionDetails"].get("text"),
                    "detail": str(r["exceptionDetails"])[:600]}
        return r.get("result", {}).get("value")

    def navigate(self, url, wait=8.0):
        self.call("Page.navigate", {"url": url})
        self.pump(wait)

    def basic_auth(self, user, password):
        token = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
        self.call("Network.setExtraHTTPHeaders",
                  {"headers": {"Authorization": "Basic " + token}})

    def screenshot(self, path):
        r = self.call("Page.captureScreenshot", {"format": "png"}, timeout=60)
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(r["data"]))
        return path

    def errors(self):
        out = []
        for e in self.events:
            if e.get("method") in ("Runtime.exceptionThrown",):
                d = e["params"].get("exceptionDetails", {})
                frames = [
                    f.get("functionName", "") + "@" + str(f.get("url", "")) + ":"
                    + str(f.get("lineNumber", 0)) + ":" + str(f.get("columnNumber", 0))
                    for f in (d.get("stackTrace", {}) or {}).get("callFrames", [])[:6]
                ]
                out.append({"text": d.get("text"), "exception": d.get("exception", {}).get("description"), "stack": frames})
        return out

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass
        if self.proc:
            self.proc.terminate()
        subprocess.run(["pkill", "-f", "remote-debugging-port=%d" % self.port],
                       capture_output=True)
