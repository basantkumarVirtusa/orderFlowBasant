from dataclasses import replace
from threading import Barrier, Thread

import pytest

from app import build_container
from domain.errors import InvalidOrderStateException
from domain.models import OrderState
from repositories.seed import build_seed_data


def _confirmed(container, ship_to, sku="SKU-1001", quantity=1):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": sku, "quantity": quantity, "unit_price": "5.00"}],
        ship_to=ship_to,
    )
    result = container.gate.validate(order.order_id)
    assert result.state is OrderState.CONFIRMED
    return order


def test_ac05_stock_is_not_deducted_before_confirmation(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 3, "unit_price": "5.00"}],
        ship_to={**ship_to_east, "line1": ""},
    )

    result = container.gate.validate(order.order_id)

    assert result.state is OrderState.ON_HOLD
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before
    assert [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id] == []


def test_ac05_release_restores_reserved_stock_once(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=3)

    container.inventory.release(order.order_id)
    container.inventory.release(order.order_id)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before
    ledger = [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id]
    assert [e.delta for e in ledger] == [-3, 3]
    assert [e.reason_code for e in ledger] == ["ORDER_RESERVATION", "ORDER_RESTORE"]


def test_ac05_concurrent_confirm_never_over_reserves_or_goes_negative(ship_to_east, clock):
    seed = build_seed_data()
    scarce = replace(
        seed,
        inventory=(
            ("WH-EAST", "SKU-1001", 3),
            ("WH-WEST", "SKU-1001", 3),
            ("WH-EAST", "SKU-2002", 0),
            ("WH-WEST", "SKU-2002", 0),
        ),
    )
    container = build_container(seed=scarce, clock=clock)
    orders = []
    for _ in range(6):
        orders.append(
            container.intake.submit(
                customer_id="cust-001",
                lines=[{"sku": "SKU-1001", "quantity": 2, "unit_price": "5.00"}],
                ship_to=ship_to_east,
            )
        )

    # Two threads race to validate and confirm every order.
    barrier = Barrier(2 * len(orders))
    outcomes: list[str] = []

    def confirm(order_id: str) -> None:
        barrier.wait()
        try:
            result = container.gate.validate(order_id)
            outcomes.append("confirmed" if result.state is OrderState.CONFIRMED else "on_hold")
        except InvalidOrderStateException:
            outcomes.append("rejected")

    threads = []
    for order in orders:
        for _ in range(2):
            threads.append(Thread(target=confirm, args=(order.order_id,)))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    east = container.inventory.on_hand("WH-EAST", "SKU-1001")
    west = container.inventory.on_hand("WH-WEST", "SKU-1001")
    assert east >= 0
    assert west >= 0

    reserved = [e for e in container.inventory_ledger.entries() if e.delta < 0]
    assert all(e.delta == -2 for e in reserved)
    assert len({e.order_id for e in reserved}) == len(reserved)
    # Initial stock across both warehouses is 6 units; reserved units must account for the rest.
    assert sum(-e.delta for e in reserved) == 6 - east - west

    # Each warehouse holds 3 units, so it fits exactly one 2-unit order: two confirm, four hold.
    assert outcomes.count("confirmed") == len(reserved) == 2
    assert outcomes.count("on_hold") == 4
    assert outcomes.count("rejected") == 6
    assert east + west == 2


def test_ac05_cancel_before_packed_restores_stock(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=4)
    worker = container.users.get("wh-worker-east-01")
    container.picker.pick(worker, order.order_id, [("SKU-1001", 4)])

    container.canceller.cancel(order.order_id)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before
    assert order.state is OrderState.CANCELLED


def test_ac05_cancel_after_packed_is_refused_and_stock_is_not_restored(container, ship_to_east):
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=1)
    worker = container.users.get("wh-worker-east-01")
    container.picker.pick(worker, order.order_id, [("SKU-1001", 1)])
    container.packer.pack(worker, order.order_id)
    after_pack = container.inventory.on_hand("WH-EAST", "SKU-1001")

    with pytest.raises(InvalidOrderStateException):
        container.canceller.cancel(order.order_id)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == after_pack
