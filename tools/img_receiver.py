#!/usr/bin/env python3
"""Tiny localhost receiver: browser POSTs generated image bytes here."""
import http.server
import os
import sys

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
counter = [0]


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = self.rfile.read(length) if length else b""
        counter[0] += 1
        name = os.path.join(OUT, f"received-{counter[0]:03d}.png")
        with open(name, "wb") as fh:
            fh.write(data)
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(b"OK")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, fmt, *args):
        pass


http.server.HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
