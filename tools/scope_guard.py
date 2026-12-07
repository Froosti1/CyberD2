#!/usr/bin/env python3
"""scope_guard — allowlist-enforcing HTTP(S) proxy for assessment tools.

Every outbound request from a tool that honours http_proxy/https_proxy is
checked against the engagement allowlist before a connection is opened. Denied
requests never leave the machine; each verdict is logged.

  scope_guard.py run --allow wondertech.ua,testaspnet.vulnweb.com -- curl -sS https://...
  scope_guard.py serve --allow ... --port 8899      (foreground proxy)

Honest limitation: tools that ignore proxy environment variables (raw sockets,
some Go binaries with their own transport, ICMP) bypass this. It is a strong
default, not a kernel-level cage.
"""
import argparse
import http.server
import json
import os
import socket
import subprocess
import sys
import threading

LOG = []
LOCK = threading.Lock()


def host_allowed(host, allow):
    host = (host or "").lower().strip(".")
    for pat in allow:
        pat = pat.lower().strip(".")
        if host == pat or host.endswith("." + pat):
            return True
    return False


def record(host, allowed, reason):
    with LOCK:
        LOG.append({"host": host, "allowed": allowed, "reason": reason})


class Proxy(http.server.BaseHTTPRequestHandler):
    allow = []
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _target(self):
        if self.command == "CONNECT":
            return self.path.split(":")[0]
        if self.path.startswith("http://") or self.path.startswith("https://"):
            rest = self.path.split("//", 1)[1]
            return rest.split("/")[0].split(":")[0]
        return (self.headers.get("Host") or "").split(":")[0]

    def _deny(self, host):
        record(host, False, "not in allowlist")
        body = json.dumps({"error": "scope_guard: host not allowed", "host": host}).encode()
        self.send_response(403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_CONNECT(self):
        host = self._target()
        if not host_allowed(host, self.allow):
            return self._deny(host)
        record(host, True, "CONNECT")
        try:
            upstream = socket.create_connection((host, int(self.path.split(":")[1])), timeout=20)
        except Exception as exc:
            self.send_response(502)
            self.end_headers()
            return
        self.send_response(200, "Connection Established")
        self.end_headers()
        self._tunnel(upstream)

    def _tunnel(self, upstream):
        client = self.connection
        upstream.settimeout(30)
        client.settimeout(30)
        try:
            while True:
                data = client.recv(65536)
                if not data:
                    break
                upstream.sendall(data)
                resp = upstream.recv(65536)
                if not resp:
                    break
                client.sendall(resp)
        except Exception:
            pass
        finally:
            upstream.close()

    def _forward(self):
        host = self._target()
        if not host_allowed(host, self.allow):
            return self._deny(host)
        record(host, True, self.command)
        path = self.path
        if path.startswith("http://"):
            path = "/" + path.split("//", 1)[1].split("/", 1)[1] if "/" in path.split("//", 1)[1] else "/"
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        try:
            conn = socket.create_connection((host, 80), timeout=20)
            req = f"{self.command} {path} HTTP/1.1\r\nHost: {host}\r\n"
            for k, v in self.headers.items():
                if k.lower() not in ("proxy-connection", "connection", "host"):
                    req += f"{k}: {v}\r\n"
            req += "Connection: close\r\n\r\n"
            conn.sendall(req.encode() + (body or b""))
            chunks = []
            while True:
                d = conn.recv(65536)
                if not d:
                    break
                chunks.append(d)
            conn.close()
            self.wfile.write(b"".join(chunks))
        except Exception as exc:
            self.send_response(502)
            self.send_header("Content-Length", "0")
            self.end_headers()

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = _forward


def serve(allow, port):
    Proxy.allow = allow
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Proxy)
    srv.serve_forever()


def run(allow, cmd, port):
    t = threading.Thread(target=serve, args=(allow, port), daemon=True)
    t.start()
    env = dict(os.environ)
    url = f"http://127.0.0.1:{port}"
    env["http_proxy"] = env["HTTP_PROXY"] = url
    env["https_proxy"] = env["HTTPS_PROXY"] = url
    env["no_proxy"] = env["NO_PROXY"] = ""
    rc = subprocess.call(cmd, env=env)
    denied = [l for l in LOG if not l["allowed"]]
    allowed = [l for l in LOG if l["allowed"]]
    print(f"\n[scope_guard] allowed={len(allowed)} denied={len(denied)}", file=sys.stderr)
    for d in denied:
        print(f"[scope_guard] BLOCKED {d['host']}", file=sys.stderr)
    return 0 if rc == 0 and not denied else (rc or 3)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve")
    s.add_argument("--allow", required=True)
    s.add_argument("--port", type=int, default=8899)

    r = sub.add_parser("run")
    r.add_argument("--allow", required=True)
    r.add_argument("--port", type=int, default=8899)
    r.add_argument("cmd", nargs=argparse.REMAINDER)

    a = ap.parse_args()
    allow = [x for x in a.allow.split(",") if x.strip()]

    if a.cmd == "serve":
        print(f"scope_guard proxy on 127.0.0.1:{a.port} allow={allow}")
        serve(allow, a.port)
        return 0

    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        raise SystemExit("nothing to run")
    return run(allow, cmd, a.port)


if __name__ == "__main__":
    sys.exit(main())
