#!/usr/bin/env python3
"""Probe the axmcp MCP server over stdio: list tools and call the ExploitDB ones."""
import json
import subprocess
import sys

SERVER = "/opt/axmcp/server.py"


def main():
    proc = subprocess.Popen(["python3", SERVER], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def send(obj):
        proc.stdin.write(json.dumps(obj) + "\n")
        proc.stdin.flush()

    def recv():
        line = proc.stdout.readline()
        if not line.strip():
            return None
        return json.loads(line)

    send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"protocolVersion": "2024-11-05"}})
    init = recv()
    print("initialize :", (init or {}).get("result", {}).get("serverInfo"))

    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = recv()["result"]["tools"]
    names = sorted(t["name"] for t in tools)
    print("toolCount  :", len(tools))
    print("names      :", ", ".join(names))

    for ident, name, args in [
        (3, "exploitdb_stats", {}),
        (4, "exploitdb_search", {"query": "apache 2.4.49", "limit": 3}),
        (5, "exploitdb_show", {"id": "50447", "limit": 700}),
    ]:
        send({"jsonrpc": "2.0", "id": ident, "method": "tools/call",
              "params": {"name": name, "arguments": args}})
        resp = recv()
        result = (resp or {}).get("result", {})
        text = ""
        for part in result.get("content") or []:
            text = part.get("text", "")
        print("\n=== %s (isError=%s) ===" % (name, result.get("isError")))
        print(text[:1200])

    proc.stdin.close()
    proc.terminate()
    err = proc.stderr.read()
    if err.strip():
        print("\nstderr:", err[:500])


if __name__ == "__main__":
    sys.exit(main())
