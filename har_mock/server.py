import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from html import escape

from .parser import HarEntry


class MockStore:
    def __init__(self, entries):
        self.entries = entries
        self._lock = threading.Lock()
        self._index = {}
        for e in entries:
            key = (e.method.upper(), e.path)
            self._index.setdefault(key, []).append(e)

    def find(self, method, path):
        with self._lock:
            candidates = self._index.get((method.upper(), path))
            if not candidates:
                return None
            return candidates[0]

    def routes(self):
        with self._lock:
            return sorted(self._index.keys())

    def stats(self):
        return {
            "entries": len(self.entries),
            "routes": len(self._index),
        }


ROUTES_HTML_HEAD = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>har-mock routes</title>
<style>
  body { font-family: system-ui, sans-serif; background: #0d1117; color: #c9d1d9; margin: 2rem; }
  h1 { font-size: 1.4rem; }
  table { border-collapse: collapse; width: 100%; max-width: 900px; }
  th, td { text-align: left; padding: 6px 10px; border-bottom: 1px solid #30363d; }
  th { color: #8b949e; font-weight: 500; }
  code { background: #161b22; padding: 2px 6px; border-radius: 4px; }
  .method { font-weight: 600; }
</style>
</head>
<body>
<h1>har-mock routes</h1>
<table>
<tr><th>Method</th><th>Path</th><th>Status</th></tr>
"""

ROUTES_HTML_TAIL = """</table>
</body>
</html>
"""


def make_handler(store, verbose=False, delay_ms=0):
    class Handler(BaseHTTPRequestHandler):
        server_version = "har-mock/0.2"

        def _send_json(self, status, obj):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _routes_page(self):
            rows = []
            for method, path in store.routes():
                entry = store.find(method, path)
                rows.append(
                    f"<tr><td class='method'>{escape(method)}</td>"
                    f"<td><code>{escape(path)}</code></td>"
                    f"<td>{entry.status if entry else ''}</td></tr>"
                )
            html = ROUTES_HTML_HEAD + "\n".join(rows) + ROUTES_HTML_TAIL
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _respond(self):
            parsed = urlparse(self.path)

            if parsed.path == "/__routes" and self.command == "GET":
                self._routes_page()
                return

            if delay_ms:
                time.sleep(delay_ms / 1000.0)

            entry = store.find(self.command, parsed.path)
            if entry is None:
                self._send_json(404, {"error": "not found", "path": parsed.path})
                return

            self.send_response(entry.status)
            sent_ct = False
            for k, v in entry.headers.items():
                if k.lower() in ("content-length", "transfer-encoding", "connection"):
                    continue
                if k.lower() == "content-type":
                    sent_ct = True
                self.send_header(k, v)
            if not sent_ct and entry.content_type:
                self.send_header("Content-Type", entry.content_type)
            self.send_header("Content-Length", str(len(entry.body)))
            self.end_headers()
            if entry.body:
                self.wfile.write(entry.body)

        def do_GET(self): self._respond()
        def do_POST(self): self._respond()
        def do_PUT(self): self._respond()
        def do_PATCH(self): self._respond()
        def do_DELETE(self): self._respond()
        def do_OPTIONS(self): self._respond()

        def log_message(self, fmt, *args):
            if verbose:
                super().log_message(fmt, *args)

    return Handler


def run_server(entries, host="127.0.0.1", port=8080, verbose=False, delay_ms=0):
    store = MockStore(entries)
    handler = make_handler(store, verbose=verbose, delay_ms=delay_ms)
    srv = ThreadingHTTPServer((host, port), handler)
    print(f"[har-mock] loaded {len(entries)} entries, {len(store._index)} routes")
    print(f"[har-mock] serving on http://{host}:{port}")
    print(f"[har-mock] routes list: http://{host}:{port}/__routes")
    if delay_ms:
        print(f"[har-mock] delay: {delay_ms} ms")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[har-mock] shutting down")
    finally:
        srv.server_close()