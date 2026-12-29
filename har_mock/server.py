import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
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


def make_handler(store, verbose=False):
    class Handler(BaseHTTPRequestHandler):
        server_version = "har-mock/0.1"

        def _respond(self):
            parsed = urlparse(self.path)
            entry = store.find(self.command, parsed.path)
            if entry is None:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "not found", "path": parsed.path}).encode())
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


def run_server(entries, host="127.0.0.1", port=8080, verbose=False):
    store = MockStore(entries)
    handler = make_handler(store, verbose=verbose)
    srv = ThreadingHTTPServer((host, port), handler)
    print(f"[har-mock] loaded {len(entries)} entries, {len(store._index)} routes")
    print(f"[har-mock] serving on http://{host}:{port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[har-mock] shutting down")
    finally:
        srv.server_close()