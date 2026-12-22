from http import HTTPStatus


def get_health() -> tuple[int, dict[str, str]]:
    return HTTPStatus.OK, {"status": "ok"}
