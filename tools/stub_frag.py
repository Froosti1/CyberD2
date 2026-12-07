#!/usr/bin/env python3
"""SSE stub that splits tool_call arguments across deltas.

/frag-task -> blocked `task` call with fragmented JSON
/frag-bash -> `bash` call without description, fragmented JSON
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


def chunk(delta, finish=None):
    return ("data: " + json.dumps({"choices": [{"index": 0, "delta": delta,
                                                "finish_reason": finish}]}) + "\n\n").encode()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        if "frag-task" in self.path:
            name = "task"
            args = '{"description":"Inspect /cables","subagent_type":"wstg-authentication"}'
        else:
            name = "bash"
            args = '{"command":"id"}'
        cut = len(args) // 2
        body = b""
        body += chunk({"role": "assistant", "content": ""})
        body += chunk({"tool_calls": [{"index": 0, "id": "call_frag", "type": "function",
                                       "function": {"name": name, "arguments": args[:cut]}}]})
        body += chunk({"tool_calls": [{"index": 0, "function": {"arguments": args[cut:]}}]})
        body += chunk({}, "tool_calls")
        body += b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("127.0.0.1", 11500), H).serve_forever()
