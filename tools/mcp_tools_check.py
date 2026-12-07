#!/usr/bin/env python3
"""Speak MCP over stdio to /opt/axmcp/server.py and list its tools."""
import json
import subprocess
import sys


def send(proc, payload):
    proc.stdin.write((json.dumps(payload) + "\n").encode())
    proc.stdin.flush()


def read(proc):
    line = proc.stdout.readline()
    if not line:
        return None
    try:
        return json.loads(line.decode())
    except Exception:
        return {"raw": line.decode("utf-8", "replace")[:200]}


def main():
    proc = subprocess.Popen([sys.executable, "/opt/axmcp/server.py"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                           "clientInfo": {"name": "check", "version": "1"}}})
    init = read(proc)
    print("initialize:", (init or {}).get("result", {}).get("serverInfo", init))
    send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    resp = read(proc) or {}
    tools = resp.get("result", {}).get("tools") or []
    print("tools: %d" % len(tools))
    for t in tools:
        print("  -", t.get("name"))
    proc.terminate()
    return 0 if len(tools) >= 16 else 1


if __name__ == "__main__":
    sys.exit(main())
