"""Static UI files from src/web. An allow-list of names prevents path traversal."""
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[1] / "web"

_CONTENT_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}


def read_ui_file(name: str) -> tuple[int, str, bytes]:
    content_type = _CONTENT_TYPES.get(name)
    if content_type is None:
        return 404, "application/json", b'{"error": "not_found"}'
    return 200, content_type, (WEB_DIR / name).read_bytes()
