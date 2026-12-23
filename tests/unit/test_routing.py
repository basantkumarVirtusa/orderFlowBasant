import time
from dataclasses import replace
from threading import Barrier, Thread

import pytest

from app import build_container
from domain.errors import InsufficientStockError, InvalidOrderStateException
from domain.models import OrderState
from repositories.seed import build_seed_data


def _submit(container, ship_to, sku="SKU-1001", quantity=1):
    return container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": sku, "quantity": quantity, "unit_price": "5.00"}],
        ship_to=ship_to,
    )


def _confirm(container, ship_to, sku="SKU-1001", quantity=1):
    order = _submit(container, ship_to, sku=sku, quantity=quantity)
    return order, container.gate.validate(order.order_id)


def test_ac03_routes_to_same_region_warehouse_with_stock(container, ship_to_east):
    _, result = _confirm(container, ship_to_east, sku="SKU-1001", quantity=2)

    assert result.state is OrderState.CONFIRMED
    assert result.warehouse_id == "WH-EAST"
    assert result.routing_reason == "PROXIMITY_STOCK_MATCH"


def test_ac03_falls_back_to_other_region_when_local_stock_missing(container, ship_to_east):
    _, result = _confirm(container, ship_to_east, sku="SKU-2002", quantity=1)

    assert result.warehouse_id == "WH-WEST"
    assert result.routing_reason == "STOCK_FALLBACK_OUT_OF_REGION"


def test_ac03_reservation_deducts_stock_and_logs_ledger_entry(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order, _ = _confirm(container, ship_to_east, sku="SKU-1001", quantity=3)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before - 3
    ledger = [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id]
    assert len(ledger) == 1
    assert ledger[0].delta == -3


def test_ac03_no_eligible_warehouse_holds_order_and_keeps_stock(container, ship_to_east):
    order, result = _confirm(container, ship_to_east, sku="SKU-1001", quantity=10_000)

    assert result.state is OrderState.ON_HOLD
    assert result.warehouse_id is None
    assert "NO_ELIGIBLE_WAREHOUSE" in result.failures
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") >= 0
    assert container.inventory.on_hand("WH-WEST", "SKU-1001") >= 0
    assert [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id] == []
    decisions = [e for e in container.routing_log.entries() if e.order_id == order.order_id]
    assert [e.reason_code for e in decisions] == ["NO_ELIGIBLE_WAREHOUSE"]


def test_ac03_routing_respects_daily_capacity(ship_to_east, clock):
    seed = build_seed_data()
    capped = tuple(
        replace(w, daily_capacity=1) if w.warehouse_id == "WH-EAST" else w
        for w in seed.warehouses
    )
    container = build_container(seed=replace(seed, warehouses=capped), clock=clock)

    _, first = _confirm(container, ship_to_east, sku="SKU-1001", quantity=1)
    _, second = _confirm(container, ship_to_east, sku="SKU-1001", quantity=1)

    assert first.warehouse_id == "WH-EAST"
    assert second.warehouse_id == "WH-WEST"


def test_ac03_routing_runs_only_once_per_order(container, ship_to_east):
    order, _ = _confirm(container, ship_to_east, sku="SKU-1001", quantity=1)

    with pytest.raises(InvalidOrderStateException):
        container.gate.validate(order.order_id)


def test_ac03_second_concurrent_route_request_is_rejected_by_order_lock(
    container, ship_to_east, monkeypatch
):
    """Regression for routing-double-reserve: two concurrent route requests for one order.

    The reserve call is slowed so that, without the per-order lock, both threads would pass the
    CREATED check before either reserves. With the lock, the second request must be rejected and
    exactly one reservation must exist.
    """
    order = _submit(container, ship_to_east, sku="SKU-1001", quantity=2)
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    real_reserve = container.inventory.reserve

    def slow_reserve(*args, **kwargs):
        time.sleep(0.05)
        return real_reserve(*args, **kwargs)

    monkeypatch.setattr(container.inventory, "reserve", slow_reserve)

    barrier = Barrier(2)
    outcomes: list[str] = []

    def route() -> None:
        barrier.wait()
        try:
            container.gate.validate(order.order_id)
            outcomes.append("routed")
        except InvalidOrderStateException:
            outcomes.append("rejected")

    threads = [Thread(target=route) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["rejected", "routed"]
    reservations = [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id]
    assert len(reservations) == 1
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before - 2


def test_ac03_reserve_never_drives_stock_negative(container):
    with pytest.raises(InsufficientStockError):
        container.inventory.reserve(
            "WH-WEST", [("SKU-1001", 10_000)], order_id="ORD-TEST"
        )
    assert container.inventory.on_hand("WH-WEST", "SKU-1001") >= 0
