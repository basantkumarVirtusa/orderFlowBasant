from dataclasses import replace

import pytest

from app import build_container
from domain.errors import InsufficientStockError, InvalidOrderStateException
from repositories.seed import build_seed_data


def _confirmed(container, ship_to, sku="SKU-1001", quantity=1):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": sku, "quantity": quantity, "unit_price": "5.00"}],
        ship_to=ship_to,
    )
    container.gate.validate(order.order_id)
    return order


def test_ac03_routes_to_same_region_warehouse_with_stock(container, ship_to_east):
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=2)

    decision = container.router.route(order.order_id)

    assert decision.warehouse_id == "WH-EAST"
    assert decision.reason_code == "PROXIMITY_STOCK_MATCH"


def test_ac03_falls_back_to_other_region_when_local_stock_missing(container, ship_to_east):
    order = _confirmed(container, ship_to_east, sku="SKU-2002", quantity=1)

    decision = container.router.route(order.order_id)

    assert decision.warehouse_id == "WH-WEST"
    assert decision.reason_code == "STOCK_FALLBACK_OUT_OF_REGION"


def test_ac03_reservation_deducts_stock_and_logs_ledger_entry(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=3)

    container.router.route(order.order_id)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before - 3
    ledger = [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id]
    assert len(ledger) == 1
    assert ledger[0].delta == -3


def test_ac03_no_eligible_warehouse_returns_reason_code_and_keeps_stock(container, ship_to_east):
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=10_000)

    decision = container.router.route(order.order_id)

    assert decision.warehouse_id is None
    assert decision.reason_code == "NO_ELIGIBLE_WAREHOUSE"
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") >= 0
    assert container.inventory.on_hand("WH-WEST", "SKU-1001") >= 0


def test_ac03_routing_respects_daily_capacity(ship_to_east, clock):
    seed = build_seed_data()
    capped = tuple(
        replace(w, daily_capacity=1) if w.warehouse_id == "WH-EAST" else w
        for w in seed.warehouses
    )
    container = build_container(seed=replace(seed, warehouses=capped), clock=clock)

    first = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=1)
    second = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=1)

    assert container.router.route(first.order_id).warehouse_id == "WH-EAST"
    assert container.router.route(second.order_id).warehouse_id == "WH-WEST"


def test_ac03_routing_requires_confirmed_order(container, ship_to_east):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 1, "unit_price": "5.00"}],
        ship_to=ship_to_east,
    )

    with pytest.raises(InvalidOrderStateException):
        container.router.route(order.order_id)


def test_ac03_reserve_never_drives_stock_negative(container):
    with pytest.raises(InsufficientStockError):
        container.inventory.reserve(
            "WH-WEST", [("SKU-1001", 10_000)], order_id="ORD-TEST"
        )
    assert container.inventory.on_hand("WH-WEST", "SKU-1001") >= 0
