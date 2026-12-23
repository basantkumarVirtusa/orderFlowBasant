"""AC-10: admin-only metrics, warehouse utilisation, SLA breaches, daily volume, pick-pack throughput."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app import build_container
from domain.errors import PermissionDeniedError
from domain.models import Role, User


@pytest.fixture
def today():
    return datetime.now(timezone.utc).date()


@pytest.fixture
def metrics_container(today, ship_to_east):
    return build_container(clock=lambda: today, now=lambda: datetime.now(timezone.utc))


def _confirmed(container, ship_to, sku="SKU-1001", quantity=1):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": sku, "quantity": quantity, "unit_price": "19.99"}],
        ship_to=ship_to,
    )
    container.gate.validate(order.order_id)
    return order


def test_ac10_admin_may_read_metrics(metrics_container):
    admin = metrics_container.users.get("admin-001")

    snapshot = metrics_container.metrics.snapshot(admin)

    assert set(snapshot) >= {
        "as_of", "sla_window_hours", "sla_breaches", "warehouses", "daily_volume", "pick_pack_throughput",
    }


@pytest.mark.parametrize("user_id", ["cust-001", "wh-worker-east-01"])
def test_ac10_non_admin_roles_are_denied(metrics_container, user_id):
    actor = metrics_container.users.get(user_id)

    with pytest.raises(PermissionDeniedError):
        metrics_container.metrics.snapshot(actor)


def test_ac10_customer_role_disguised_as_admin_id_is_still_denied(metrics_container):
    impostor = User("admin-001", Role.CUSTOMER, warehouse_id=None)

    with pytest.raises(PermissionDeniedError):
        metrics_container.metrics.snapshot(impostor)


def test_ac10_warehouse_utilisation_is_decimal_percentage_of_capacity(metrics_container, ship_to_east):
    _confirmed(metrics_container, ship_to_east)
    admin = metrics_container.users.get("admin-001")

    snapshot = metrics_container.metrics.snapshot(admin)

    east = next(w for w in snapshot["warehouses"] if w["warehouse_id"] == "WH-EAST")
    assert east["assigned_today"] == 1
    assert east["daily_capacity"] == 50
    assert isinstance(east["utilisation_pct"], Decimal)
    assert east["utilisation_pct"] == Decimal("2.00")


def test_ac10_orders_inside_sla_window_are_not_breaches(metrics_container, ship_to_east):
    _confirmed(metrics_container, ship_to_east)
    admin = metrics_container.users.get("admin-001")

    snapshot = metrics_container.metrics.snapshot(admin)

    assert snapshot["sla_window_hours"] == 24
    assert snapshot["sla_breaches"] == 0


def test_ac10_sla_breach_when_as_of_is_past_window(ship_to_east, today):
    now = datetime.now(timezone.utc)
    container = build_container(clock=lambda: today, now=lambda: now + timedelta(hours=25))
    _confirmed(container, ship_to_east)
    cancelled = _confirmed(container, ship_to_east)
    container.canceller.cancel_as(container.users.get("cust-001"), cancelled.order_id)

    snapshot = container.metrics.snapshot(container.users.get("admin-001"))

    assert snapshot["sla_breaches"] == 1


def test_ac10_daily_volume_groups_orders_by_day_and_current_status(metrics_container, ship_to_east, today):
    _confirmed(metrics_container, ship_to_east)
    order = _confirmed(metrics_container, ship_to_east)
    metrics_container.canceller.cancel_as(metrics_container.users.get("cust-001"), order.order_id)

    snapshot = metrics_container.metrics.snapshot(metrics_container.users.get("admin-001"))

    day = snapshot["daily_volume"][today.isoformat()]
    assert day == {"CONFIRMED": 1, "CANCELLED": 1}


def test_ac10_pick_pack_throughput_counts_todays_picks_and_packs_per_warehouse(metrics_container, ship_to_east):
    order = _confirmed(metrics_container, ship_to_east)
    worker = metrics_container.users.get("wh-worker-east-01")
    metrics_container.picker.pick(worker, order.order_id, [("SKU-1001", 1)])
    metrics_container.packer.pack(worker, order.order_id)

    snapshot = metrics_container.metrics.snapshot(metrics_container.users.get("admin-001"))

    assert snapshot["pick_pack_throughput"]["WH-EAST"] == {"picked": 1, "packed": 1}


def test_ac10_metrics_contain_aggregates_only_and_no_pii(metrics_container, ship_to_east):
    _confirmed(metrics_container, ship_to_east)

    snapshot = metrics_container.metrics.snapshot(metrics_container.users.get("admin-001"))

    rendered = repr(snapshot)
    for secret in ("customer@example.com", "+15550000001", "1 Synthetic Way", "cust-001"):
        assert secret not in rendered
