"""HTTP entry point. Controllers delegate to services; they never touch repositories directly."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from controllers.health import get_health


def make_server(container, host: str, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/health":
                status, body = get_health()
            else:
                status, body = 404, {"error": "not_found"}
            payload = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args) -> None:
            return

    server = ThreadingHTTPServer((host, port), Handler)
    server.container = container
    return server
