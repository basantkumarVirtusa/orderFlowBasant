"""AC-09: chronological timeline, UTC timestamps, warehouse details, tracking_id once PACKED, NFR-03/04."""
import json
from datetime import datetime, timezone

import pytest

from domain.errors import NotFoundError, PermissionDeniedError
from domain.models import OrderState, Role, User


def _submit_confirmed(container, ship_to):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}],
        ship_to=ship_to,
    )
    container.gate.validate(order.order_id)
    return order


def _packed(container, ship_to):
    order = _submit_confirmed(container, ship_to)
    worker = container.users.get("wh-worker-east-01")
    container.picker.pick(worker, order.order_id, [("SKU-1001", 1)])
    label = container.packer.pack(worker, order.order_id)
    return order, label


def test_ac09_timeline_lists_transitions_in_chronological_order(container, ship_to_east):
    order, _ = _packed(container, ship_to_east)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    assert [e.to_state for e in timeline.events] == [
        OrderState.CREATED, OrderState.CONFIRMED, OrderState.PICKED, OrderState.PACKED,
    ]
    assert timeline.events[0].from_state is None
    assert timeline.events[1].from_state is OrderState.CREATED
    assert timeline.current_state is OrderState.PACKED


def test_ac09_timestamps_are_utc_and_never_decrease(container, ship_to_east):
    order, _ = _packed(container, ship_to_east)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    stamps = [e.occurred_at for e in timeline.events]
    assert all(isinstance(s, datetime) and s.tzinfo is not None for s in stamps)
    assert all(s.utcoffset().total_seconds() == 0 for s in stamps)
    assert stamps == sorted(stamps)


def test_ac09_assigned_warehouse_details_without_worker_pii(container, ship_to_east):
    order, _ = _packed(container, ship_to_east)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    assert timeline.warehouse is not None
    assert timeline.warehouse.warehouse_id == "WH-EAST"
    assert timeline.warehouse.name == "East Synthetic DC"
    rendered = json.dumps(
        {"warehouse": timeline.warehouse.warehouse_id, "name": timeline.warehouse.name}
    )
    assert "wh-worker-east-01" not in rendered


def test_ac09_warehouse_is_none_when_order_was_never_routed(container, ship_to_east):
    incomplete = dict(ship_to_east, name="")
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}],
        ship_to=incomplete,
    )
    container.gate.validate(order.order_id)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    assert timeline.current_state is OrderState.ON_HOLD
    assert timeline.warehouse is None
    assert timeline.tracking_id is None


def test_ac09_tracking_id_is_absent_before_packed(container, ship_to_east):
    order = _submit_confirmed(container, ship_to_east)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    assert timeline.tracking_id is None


def test_ac09_tracking_id_matches_label_once_packed(container, ship_to_east):
    order, label = _packed(container, ship_to_east)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    assert timeline.tracking_id == label.tracking_id
    assert timeline.tracking_id.startswith("TRK-")


def test_ac09_owning_customer_may_view_timeline(container, ship_to_east):
    order = _submit_confirmed(container, ship_to_east)
    customer = container.users.get("cust-001")

    assert container.timeline.get(customer, order.order_id).order_id == order.order_id


def test_ac09_other_customer_is_denied(container, ship_to_east):
    order = _submit_confirmed(container, ship_to_east)
    other = User("cust-002", Role.CUSTOMER, warehouse_id=None)

    with pytest.raises(PermissionDeniedError):
        container.timeline.get(other, order.order_id)


def test_ac09_worker_of_assigned_warehouse_may_view_timeline(container, ship_to_east):
    order = _submit_confirmed(container, ship_to_east)
    worker = container.users.get("wh-worker-east-01")

    assert container.timeline.get(worker, order.order_id).order_id == order.order_id


def test_ac09_worker_of_other_warehouse_is_denied(container, ship_to_east):
    order = _submit_confirmed(container, ship_to_east)
    west_worker = User("wh-worker-west-01", Role.WAREHOUSE_WORKER, warehouse_id="WH-WEST")

    with pytest.raises(PermissionDeniedError):
        container.timeline.get(west_worker, order.order_id)


def test_ac09_admin_may_view_any_timeline(container, ship_to_east):
    order = _submit_confirmed(container, ship_to_east)
    admin = container.users.get("admin-001")

    assert container.timeline.get(admin, order.order_id).order_id == order.order_id


def test_ac09_unknown_order_raises_not_found(container):
    customer = container.users.get("cust-001")

    with pytest.raises(NotFoundError):
        container.timeline.get(customer, "ORD-DOES-NOT-EXIST")


def test_ac09_timeline_never_exposes_ship_to_or_contact_data(container, ship_to_east):
    order, _ = _packed(container, ship_to_east)
    customer = container.users.get("cust-001")

    timeline = container.timeline.get(customer, order.order_id)

    rendered = repr(timeline)
    for secret in ("customer@example.com", "+15550000001", "1 Synthetic Way", "Test Customer"):
        assert secret not in rendered
    assert "ship_to" not in rendered
