#!/usr/bin/env python3
"""Stub OpenAI-compatible upstream that always asks for the `task` tool.

Used to prove the shim drops calls to tools that were never advertised,
without depending on model behaviour.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        chunks = [
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""},
                          "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "id": "call_stub1", "type": "function",
                 "function": {"name": "task",
                              "arguments": "{\"description\":\"Inspect /cables\",\"subagent_type\":\"wstg-authentication\"}"}}]},
                "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        ]
        body = b""
        for c in chunks:
            body += ("data: " + json.dumps(c) + "\n\n").encode()
        body += b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("127.0.0.1", 11500), H).serve_forever()
