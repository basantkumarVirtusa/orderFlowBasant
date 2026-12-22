import json
import threading
import time
from urllib.request import urlopen

from app import build_container
from controllers.http import make_server


def test_nfr07_health_endpoint_returns_200_within_one_second():
    container = build_container()
    started = time.monotonic()
    server = make_server(container, host="127.0.0.1", port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        port = server.server_address[1]
        with urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as response:
            elapsed = time.monotonic() - started
            body = json.loads(response.read())

        assert response.status == 200
        assert body == {"status": "ok"}
        assert elapsed < 1.0
    finally:
        server.shutdown()
        server.server_close()
