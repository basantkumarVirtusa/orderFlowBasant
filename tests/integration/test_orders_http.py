"""AC-08, AC-09, AC-10 over HTTP: routes, X-User-Id identity, status-code mapping, static UI."""
import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from app import build_container
from controllers.http import make_server

SHIP_TO = {
    "name": "Test Customer",
    "line1": "1 Synthetic Way",
    "city": "Springfield",
    "postal_code": "00001",
    "region": "EAST",
    "phone": "+15550000001",
    "email": "customer@example.com",
}


@pytest.fixture
def server():
    container = build_container()
    srv = make_server(container, host="127.0.0.1", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def _call(server, method, path, user=None, body=None):
    port = server.server_address[1]
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if user is not None:
        headers["X-User-Id"] = user
    request = Request(f"http://127.0.0.1:{port}{path}", data=data, method=method, headers=headers)
    try:
        with urlopen(request, timeout=2) as response:
            return response.status, response.headers.get("Content-Type"), response.read()
    except HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type"), exc.read()


def _json(server, method, path, user=None, body=None):
    status, _, raw = _call(server, method, path, user=user, body=body)
    return status, json.loads(raw)


def _create_order(server, quantity=1):
    body = {"lines": [{"sku": "SKU-1001", "quantity": quantity, "unit_price": "19.99"}], "ship_to": SHIP_TO}
    return _json(server, "POST", "/orders", user="cust-001", body=body)


def test_ac08_http_cancel_returns_200_with_refund_and_state(server):
    _, created = _create_order(server, quantity=2)

    status, body = _json(server, "POST", f"/orders/{created['order_id']}/cancel", user="cust-001")

    assert status == 200
    assert body["state"] == "CANCELLED"
    assert body["refund"] == {"amount": "39.98", "currency": "USD"}


def test_ac08_http_cancel_after_pack_returns_409(server):
    _, created = _create_order(server)
    order_id = created["order_id"]
    _json(server, "POST", f"/orders/{order_id}/pick", user="wh-worker-east-01",
          body={"collected": [{"sku": "SKU-1001", "quantity": 1}]})
    _json(server, "POST", f"/orders/{order_id}/pack", user="wh-worker-east-01")

    status, body = _json(server, "POST", f"/orders/{order_id}/cancel", user="cust-001")

    assert status == 409
    assert "error" in body


def test_ac08_http_cancel_by_other_customer_returns_403(server):
    _, created = _create_order(server)

    status, _ = _json(server, "POST", f"/orders/{created['order_id']}/cancel", user="cust-002")

    assert status == 403


def test_ac09_http_timeline_returns_events_warehouse_and_tracking_after_pack(server):
    _, created = _create_order(server)
    order_id = created["order_id"]
    _json(server, "POST", f"/orders/{order_id}/pick", user="wh-worker-east-01",
          body={"collected": [{"sku": "SKU-1001", "quantity": 1}]})
    _, packed = _json(server, "POST", f"/orders/{order_id}/pack", user="wh-worker-east-01")

    status, body = _json(server, "GET", f"/orders/{order_id}/timeline", user="cust-001")

    assert status == 200
    assert [e["to_state"] for e in body["events"]] == ["CREATED", "CONFIRMED", "PICKED", "PACKED"]
    assert all(e["occurred_at"].endswith("Z") for e in body["events"])
    assert body["warehouse"] == {"warehouse_id": "WH-EAST", "name": "East Synthetic DC"}
    assert body["tracking_id"] == packed["tracking_id"]
    rendered = json.dumps(body)
    assert "customer@example.com" not in rendered
    assert "+15550000001" not in rendered


def test_ac09_http_timeline_without_header_returns_401(server):
    _, created = _create_order(server)

    status, _ = _json(server, "GET", f"/orders/{created['order_id']}/timeline")

    assert status == 401


def test_ac09_http_timeline_for_unknown_user_returns_401(server):
    _, created = _create_order(server)

    status, _ = _json(server, "GET", f"/orders/{created['order_id']}/timeline", user="nobody")

    assert status == 401


def test_ac09_http_timeline_for_unknown_order_returns_404(server):
    status, _ = _json(server, "GET", "/orders/ORD-MISSING/timeline", user="cust-001")

    assert status == 404


def test_ac10_http_metrics_for_admin_returns_200(server):
    _create_order(server)

    status, body = _json(server, "GET", "/admin/metrics", user="admin-001")

    assert status == 200
    assert body["sla_window_hours"] == 24
    assert body["warehouses"][0]["utilisation_pct"] is not None


@pytest.mark.parametrize("user", ["cust-001", "wh-worker-east-01"])
def test_ac10_http_metrics_for_non_admin_returns_403(server, user):
    status, _ = _json(server, "GET", "/admin/metrics", user=user)

    assert status == 403


def test_ac10_http_metrics_without_header_returns_401(server):
    status, _ = _json(server, "GET", "/admin/metrics")

    assert status == 401


def test_ui_index_is_served_as_html(server):
    status, content_type, raw = _call(server, "GET", "/")

    assert status == 200
    assert content_type.startswith("text/html")
    assert b"OrderFlow" in raw


def test_ui_static_path_traversal_is_refused(server):
    status, _, _ = _call(server, "GET", "/static/..%2F..%2Fapp.py")

    assert status == 404
