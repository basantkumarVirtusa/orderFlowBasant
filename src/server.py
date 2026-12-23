"""Local entry point: python src/server.py [port]. Binds to 127.0.0.1 only."""
import sys

from app import build_container
from controllers.http import make_server


def main(argv: list[str]) -> None:
    port = int(argv[1]) if len(argv) > 1 else 8000
    server = make_server(build_container(), host="127.0.0.1", port=port)
    print(f"OrderFlow listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main(sys.argv)
