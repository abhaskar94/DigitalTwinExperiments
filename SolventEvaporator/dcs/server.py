"""Web server for the HMI: static screens, a live stream and a small JSON API (standard library only)."""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from sim.describe import model_info
from dcs.system import STREAM_S, public_spec

HMI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hmi")
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}
PAGES = {"/": "index.html", "/overview": "index.html", "/trends": "trends.html"}


def make_handler(system):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):      # keep the console quiet
            pass

        def _json(self, obj, status=200):
            body = json.dumps(obj, default=float).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _file(self, name):
            path = os.path.normpath(os.path.join(HMI_DIR, name))
            if not path.startswith(HMI_DIR) or not os.path.isfile(path):
                self._json({"error": "Not found"}, 404)
                return
            with open(path, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", TYPES.get(os.path.splitext(path)[1], "application/octet-stream"))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            q = parse_qs(url.query)
            if url.path in PAGES:
                return self._file(PAGES[url.path])
            if url.path.startswith("/hmi/"):
                return self._file(url.path[len("/hmi/"):])
            if url.path == "/api/state":
                return self._json(system.snapshot())
            if url.path == "/api/history":
                window = float(q.get("window", ["3600"])[0])
                points = int(q.get("points", ["1500"])[0])   # 0 = every stored row (CSV download)
                end = q.get("end", [None])[0]               # plant seconds; omitted = now (live)
                return self._json(system.history(window=window, max_points=points,
                                                 end=float(end) if end not in (None, "") else None))
            if url.path == "/api/spec":
                return self._json(public_spec())
            if url.path == "/api/model":
                return self._json(model_info())
            if url.path == "/api/stream":
                return self._stream()
            self._json({"error": "Not found"}, 404)

        def _stream(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            try:
                while True:
                    data = json.dumps(system.snapshot(), default=float)
                    self.wfile.write(f"data: {data}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(STREAM_S)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                return

        def do_POST(self):
            url = urlparse(self.path)
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n > 100_000:
                    return self._json({"error": "Request is too large."}, 413)
                body = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, json.JSONDecodeError):
                return self._json({"error": "The request wasn't valid JSON"}, 400)
            try:
                if url.path == "/api/write":
                    v = system.write(body.get("field"), body.get("value"))
                    return self._json({"ok": True, "value": v})
                if url.path == "/api/speed":
                    system.set_speed(body.get("speed"))
                    return self._json({"ok": True})
                if url.path == "/api/pause":
                    system.set_paused(body.get("paused", True))
                    return self._json({"ok": True})
                if url.path == "/api/reset":
                    system.reset()
                    return self._json({"ok": True})
                if url.path == "/api/scenario":
                    system.run_scenario(body.get("name"))
                    return self._json({"ok": True})
                if url.path == "/api/mode":
                    system.set_mode(body.get("mode"))
                    return self._json({"ok": True})
                if url.path == "/api/take-back":      # disconnect the client, set the setpoints here
                    system.take_back()
                    return self._json({"ok": True})
                if url.path == "/api/release":        # let an OPC UA client take the setpoints
                    system.release()
                    return self._json({"ok": True})
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            self._json({"error": "Not found"}, 404)

    return Handler


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # a browser closing a tab or reloading drops its connection; that is normal, not an error
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionError, OSError)):
            return
        super().handle_error(request, client_address)


def serve(system, host="127.0.0.1", port=None):
    from sim.spec import TWIN
    httpd = QuietServer((host, port or TWIN["http_port"]), make_handler(system))
    httpd.daemon_threads = True
    return httpd
