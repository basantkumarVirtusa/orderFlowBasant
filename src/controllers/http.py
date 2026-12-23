"""HTTP entry point. Controllers delegate to services; they never touch repositories directly.

Identity is the X-User-Id header (local demo scope). Domain errors map to HTTP status codes here.
"""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from controllers import orders
from controllers.health import get_health
from controllers.static_files import read_ui_file
from domain.errors import (
    DomainError,
    InsufficientStockError,
    InvalidOrderStateException,
    InvalidRequestError,
    NotFoundError,
    PartialPickException,
    PermissionDeniedError,
    UnauthenticatedError,
)

_ORDER_ID = r"([^/]+)"
_ROUTES = [
    ("POST", re.compile(r"^/orders$"), lambda c, u, m, b: orders.create_order(c, u, _json_body(b))),
    (
        "POST",
        re.compile(rf"^/orders/{_ORDER_ID}/pick$"),
        lambda c, u, m, b: orders.pick_order(c, u, m.group(1), _json_body(b)),
    ),
    ("POST", re.compile(rf"^/orders/{_ORDER_ID}/pack$"), lambda c, u, m, b: orders.pack_order(c, u, m.group(1))),
    (
        "POST",
        re.compile(rf"^/orders/{_ORDER_ID}/cancel$"),
        lambda c, u, m, b: orders.cancel_order(c, u, m.group(1)),
    ),
    (
        "GET",
        re.compile(rf"^/orders/{_ORDER_ID}/timeline$"),
        lambda c, u, m, b: orders.get_timeline(c, u, m.group(1)),
    ),
    ("GET", re.compile(r"^/admin/metrics$"), lambda c, u, m, b: orders.get_admin_metrics(c, u)),
]


def _json_body(raw: bytes) -> dict:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise InvalidRequestError("request body must be valid JSON") from exc
    if not isinstance(parsed, dict):
        raise InvalidRequestError("request body must be a JSON object")
    return parsed


def _error_status(exc: DomainError) -> int:
    if isinstance(exc, UnauthenticatedError):
        return 401
    if isinstance(exc, PermissionDeniedError):
        return 403
    if isinstance(exc, NotFoundError):
        return 404
    if isinstance(exc, (InvalidOrderStateException, PartialPickException, InsufficientStockError)):
        return 409
    return 400


def _encode(status: int, body: dict) -> tuple[int, str, bytes]:
    return status, "application/json", json.dumps(body).encode("utf-8")


def route(container, method: str, raw_path: str, user_id: str | None, raw_body: bytes) -> tuple[int, str, bytes]:
    path = urlsplit(raw_path).path
    try:
        if method == "GET" and path == "/health":
            status, body = get_health()
            return _encode(status, body)
        if method == "GET" and path in ("/", "/index.html"):
            return read_ui_file("index.html")
        if method == "GET" and path.startswith("/static/"):
            return read_ui_file(path[len("/static/"):])
        for route_method, pattern, handler in _ROUTES:
            match = pattern.match(path)
            if route_method == method and match:
                status, body = handler(container, user_id, match, raw_body)
                return _encode(status, body)
        return _encode(404, {"error": "not_found"})
    except DomainError as exc:
        return _encode(_error_status(exc), {"error": type(exc).__name__, "message": str(exc)})


def make_server(container, host: str, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            raw_body = self.rfile.read(length) if length else b""
            status, content_type, payload = route(
                container, method, self.path, self.headers.get("X-User-Id"), raw_body
            )
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args) -> None:
            return

    server = ThreadingHTTPServer((host, port), Handler)
    server.container = container
    return server
