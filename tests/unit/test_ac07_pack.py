"""AC-07: pack, stubbed shipping label, fixed-point shipping cost, immutable tracking_id."""
import dataclasses
import logging
from decimal import Decimal

import pytest

from app import build_container
from domain.errors import InvalidOrderStateException, PermissionDeniedError
from domain.models import OrderState, Role, User
from domain.shipping_policy import PLACEHOLDER_RATE_TABLE, ShippingRateTable, WeightTier


def _picked(container, ship_to, lines):
    order = container.intake.submit(customer_id="cust-001", lines=lines, ship_to=ship_to)
    container.gate.validate(order.order_id)
    worker = container.users.get("wh-worker-east-01")
    container.picker.pick(worker, order.order_id, [(l["sku"], l["quantity"]) for l in lines])
    return order, worker


def test_ac07_pack_generates_label_with_decimal_cost_from_zone_and_weight(container, ship_to_east):
    # 2 x 800 g = 1600 g (tier up to 5000 g, surcharge 2.50) + ZONE-A base 4.00 = 6.50
    order, worker = _picked(container, ship_to_east, [{"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}])

    label = container.packer.pack(worker, order.order_id)

    assert order.state is OrderState.PACKED
    assert isinstance(label.shipping_cost, Decimal)
    assert label.shipping_cost == Decimal("6.50")
    assert label.zone == "ZONE-A"
    assert label.weight_grams == 1600
    assert label.tracking_id.startswith("TRK-")


def test_ac07_tracking_id_is_recorded_once_and_cannot_be_rewritten(container, ship_to_east):
    order, worker = _picked(container, ship_to_east, [{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}])
    label = container.packer.pack(worker, order.order_id)

    with pytest.raises(InvalidOrderStateException):
        container.packer.pack(worker, order.order_id)

    stored = [e for e in container.shipping_labels.entries() if e.order_id == order.order_id]
    assert stored == [label]
    assert dataclasses.is_dataclass(label)
    with pytest.raises(dataclasses.FrozenInstanceError):
        label.tracking_id = "TRK-OVERWRITE"


def test_ac07_pack_requires_picked_state(container, ship_to_east):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}],
        ship_to=ship_to_east,
    )
    container.gate.validate(order.order_id)
    worker = container.users.get("wh-worker-east-01")

    with pytest.raises(InvalidOrderStateException):
        container.packer.pack(worker, order.order_id)


def test_ac07_pack_denied_for_worker_of_other_warehouse(container, ship_to_east):
    order, _ = _picked(container, ship_to_east, [{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}])
    west_worker = User("wh-worker-west-01", Role.WAREHOUSE_WORKER, warehouse_id="WH-WEST")

    with pytest.raises(PermissionDeniedError):
        container.packer.pack(west_worker, order.order_id)

    assert order.state is OrderState.PICKED


def test_ac07_shipping_rates_are_configurable_and_decimal_only():
    table = ShippingRateTable(
        zone_by_region={"EAST": "Z1"},
        default_zone="Z2",
        zone_base_fee={"Z1": Decimal("1.10"), "Z2": Decimal("3.30")},
        weight_tiers=(WeightTier(500, Decimal("0.05")), WeightTier(None, Decimal("0.15"))),
    )

    assert table.cost("EAST", 400) == Decimal("1.15")
    assert table.cost("EAST", 501) == Decimal("1.25")
    assert table.cost("MOON", 100) == Decimal("3.35")
    assert isinstance(table.cost("EAST", 1), Decimal)


def test_ac07_placeholder_table_is_injected_into_container(ship_to_east, clock):
    custom = dataclasses.replace(PLACEHOLDER_RATE_TABLE, zone_base_fee={
        "ZONE-A": Decimal("0.00"), "ZONE-B": Decimal("0.00"), "ZONE-C": Decimal("0.00"),
    })
    container = build_container(clock=clock, rate_table=custom)
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}],
        ship_to=ship_to_east,
    )
    container.gate.validate(order.order_id)
    worker = container.users.get("wh-worker-east-01")
    container.picker.pick(worker, order.order_id, [("SKU-1001", 1)])

    label = container.packer.pack(worker, order.order_id)

    assert label.shipping_cost == Decimal("0.00")


def test_ac07_pack_emits_structured_json_log_with_correlation_and_order_id(container, ship_to_east, caplog):
    order, worker = _picked(container, ship_to_east, [{"sku": "SKU-1001", "quantity": 1, "unit_price": "19.99"}])

    with caplog.at_level(logging.INFO, logger="orderflow"):
        container.packer.pack(worker, order.order_id)

    records = [r.getMessage() for r in caplog.records if '"order_packed"' in r.getMessage()]
    assert len(records) == 1
    assert f'"order_id": "{order.order_id}"' in records[0]
    assert f'"correlation_id": "{order.correlation_id}"' in records[0]
    assert "ship_to" not in records[0]
    assert "customer@example.com" not in records[0]
