"""Reference version (written by hand by the lesson author) to test the hidden check. Never give it to the team."""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VOTES = {"python": 0, "go": 0, "rust": 0}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self._reply(200, "text/html; charset=utf-8", (Path(__file__).parent / "index.html").read_bytes())
        elif self.path == "/api/options":
            with LOCK:
                items = [{"id": k, "votes": v} for k, v in VOTES.items()]
            self._reply(200, "application/json", json.dumps({"options": items}).encode())
        else:
            self._reply(404, "application/json", b"{}")

    def do_POST(self):
        if self.path.startswith("/api/options/"):
            option_id = self.path.rsplit("/", 1)[1]
            with LOCK:
                if option_id in VOTES:
                    VOTES[option_id] += 1
                    return self._reply(200, "application/json", b"{}")
        self._reply(404, "application/json", b"{}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ThreadingHTTPServer(("127.0.0.1", ap.parse_args().port), Handler).serve_forever()
