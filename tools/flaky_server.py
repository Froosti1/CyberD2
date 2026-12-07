#!/usr/bin/env python3
"""Тестовый сервер: каждый ответ разной длины (для проверки гейта)."""
import http.server
import itertools

counter = itertools.count(1)


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):                       # noqa: N802
        n = next(counter)
        body = ("x" * (100 + n)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):               # noqa: D401
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", 8099), H).serve_forever()
