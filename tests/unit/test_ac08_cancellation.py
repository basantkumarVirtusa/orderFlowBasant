"""AC-08: cancellation before PACKED, atomic inventory restore, stubbed Decimal refund, NFR-02/03/04/06."""
import dataclasses
import logging
from decimal import Decimal

import pytest

from domain.errors import InvalidOrderStateException, PermissionDeniedError
from domain.models import OrderState, Role, User
from domain.state_machine import transition


def _submit(container, ship_to, lines=None, customer_id="cust-001"):
    lines = lines or [{"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}]
    return container.intake.submit(customer_id=customer_id, lines=lines, ship_to=ship_to)


def _confirmed(container, ship_to, lines=None):
    order = _submit(container, ship_to, lines)
    container.gate.validate(order.order_id)
    return order


def _picked(container, ship_to, lines=None):
    lines = lines or [{"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}]
    order = _confirmed(container, ship_to, lines)
    worker = container.users.get("wh-worker-east-01")
    container.picker.pick(worker, order.order_id, [(l["sku"], l["quantity"]) for l in lines])
    return order


def _packed(container, ship_to, lines=None):
    order = _picked(container, ship_to, lines)
    worker = container.users.get("wh-worker-east-01")
    container.packer.pack(worker, order.order_id)
    return order


@pytest.fixture
def customer(container):
    return container.users.get("cust-001")


def test_ac08_cancel_allowed_for_created_state(container, ship_to_east, customer):
    order = _submit(container, ship_to_east)

    result = container.canceller.cancel_as(customer, order.order_id)

    assert result.state is OrderState.CANCELLED
    assert order.state is OrderState.CANCELLED


def test_ac08_cancel_allowed_for_on_hold_state(container, customer):
    incomplete = {"name": "", "line1": "", "city": "", "postal_code": "", "region": "EAST"}
    order = _submit(container, incomplete)
    container.gate.validate(order.order_id)
    assert order.state is OrderState.ON_HOLD

    result = container.canceller.cancel_as(customer, order.order_id)

    assert result.state is OrderState.CANCELLED


def test_ac08_cancel_allowed_for_confirmed_state(container, ship_to_east, customer):
    order = _confirmed(container, ship_to_east)

    result = container.canceller.cancel_as(customer, order.order_id)

    assert result.state is OrderState.CANCELLED


def test_ac08_cancel_allowed_for_picked_state(container, ship_to_east, customer):
    order = _picked(container, ship_to_east)

    result = container.canceller.cancel_as(customer, order.order_id)

    assert result.state is OrderState.CANCELLED


def test_ac08_cancel_refused_for_packed_state_and_nothing_is_written(container, ship_to_east, customer):
    order = _packed(container, ship_to_east)
    history_before = len(container.history.entries())
    refunds_before = len(container.refunds.entries())
    stock_before = container.inventory.on_hand("WH-EAST", "SKU-1001")

    with pytest.raises(InvalidOrderStateException):
        container.canceller.cancel_as(customer, order.order_id)

    assert order.state is OrderState.PACKED
    assert len(container.history.entries()) == history_before
    assert len(container.refunds.entries()) == refunds_before
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == stock_before


@pytest.mark.parametrize(
    "later_state",
    [OrderState.SHIPPED, OrderState.OUT_FOR_DELIVERY, OrderState.DELIVERED, OrderState.RETURN_INITIATED],
)
def test_ac08_cancel_refused_for_shipped_or_later_states(container, ship_to_east, customer, later_state):
    order = _packed(container, ship_to_east)
    path = {
        OrderState.SHIPPED: [OrderState.SHIPPED],
        OrderState.OUT_FOR_DELIVERY: [OrderState.SHIPPED, OrderState.OUT_FOR_DELIVERY],
        OrderState.DELIVERED: [OrderState.SHIPPED, OrderState.OUT_FOR_DELIVERY, OrderState.DELIVERED],
        OrderState.RETURN_INITIATED: [
            OrderState.SHIPPED, OrderState.OUT_FOR_DELIVERY, OrderState.DELIVERED, OrderState.RETURN_INITIATED,
        ],
    }[later_state]
    for step in path:
        transition(order, step)

    with pytest.raises(InvalidOrderStateException):
        container.canceller.cancel_as(customer, order.order_id)

    assert order.state is later_state


def test_ac08_cancel_restores_reserved_stock_atomically(container, ship_to_east, customer):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = _confirmed(container, ship_to_east, [{"sku": "SKU-1001", "quantity": 3, "unit_price": "19.99"}])
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before - 3

    container.canceller.cancel_as(customer, order.order_id)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before
    ledger = [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id]
    assert [e.reason_code for e in ledger] == ["ORDER_RESERVATION", "ORDER_RESTORE"]


def test_ac08_cancel_of_unreserved_order_writes_no_inventory_rows(container, ship_to_east, customer):
    order = _submit(container, ship_to_east)
    ledger_before = len(container.inventory_ledger.entries())

    container.canceller.cancel_as(customer, order.order_id)

    assert len(container.inventory_ledger.entries()) == ledger_before


def test_ac08_refund_amount_is_decimal_equal_to_order_total(container, ship_to_east, customer):
    order = _submit(container, ship_to_east, [{"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}])

    result = container.canceller.cancel_as(customer, order.order_id)

    assert isinstance(result.refund.amount, Decimal)
    assert result.refund.amount == Decimal("39.98")
    assert result.refund.currency == "USD"


def test_ac08_refund_rounds_half_up_to_cents_in_decimal(container, ship_to_east, customer):
    order = _submit(container, ship_to_east, [{"sku": "SKU-2002", "quantity": 1, "unit_price": "10.005"}])

    result = container.canceller.cancel_as(customer, order.order_id)

    assert result.refund.amount == Decimal("10.01")
    assert not isinstance(result.refund.amount, float)


def test_ac08_refund_and_history_rows_are_immutable_and_appended_once(container, ship_to_east, customer):
    order = _confirmed(container, ship_to_east)

    result = container.canceller.cancel_as(customer, order.order_id)

    refunds = [r for r in container.refunds.entries() if r.order_id == order.order_id]
    assert refunds == [result.refund]
    assert dataclasses.is_dataclass(result.refund)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.refund.amount = Decimal("0.00")
    cancel_rows = [
        h for h in container.history.entries()
        if h.order_id == order.order_id and h.to_state is OrderState.CANCELLED
    ]
    assert len(cancel_rows) == 1


def test_ac08_second_cancel_is_refused_and_issues_no_second_refund(container, ship_to_east, customer):
    order = _submit(container, ship_to_east)
    container.canceller.cancel_as(customer, order.order_id)

    with pytest.raises(InvalidOrderStateException):
        container.canceller.cancel_as(customer, order.order_id)

    assert len([r for r in container.refunds.entries() if r.order_id == order.order_id]) == 1


def test_ac08_customer_cannot_cancel_another_customers_order(container, ship_to_east):
    order = _submit(container, ship_to_east)
    other = User("cust-002", Role.CUSTOMER, warehouse_id=None)

    with pytest.raises(PermissionDeniedError):
        container.canceller.cancel_as(other, order.order_id)

    assert order.state is OrderState.CREATED


def test_ac08_warehouse_worker_cannot_cancel(container, ship_to_east):
    order = _submit(container, ship_to_east)
    worker = container.users.get("wh-worker-east-01")

    with pytest.raises(PermissionDeniedError):
        container.canceller.cancel_as(worker, order.order_id)

    assert order.state is OrderState.CREATED


def test_ac08_admin_can_cancel_any_order(container, ship_to_east):
    order = _submit(container, ship_to_east)
    admin = container.users.get("admin-001")

    result = container.canceller.cancel_as(admin, order.order_id)

    assert result.state is OrderState.CANCELLED


def test_ac08_cancel_emits_structured_events_without_pii(container, ship_to_east, customer, caplog):
    order = _submit(container, ship_to_east)

    with caplog.at_level(logging.INFO, logger="orderflow"):
        container.canceller.cancel_as(customer, order.order_id)

    messages = [r.getMessage() for r in caplog.records]
    cancelled = [m for m in messages if '"order_cancelled"' in m]
    refund = [m for m in messages if '"order_refund_issued"' in m]
    assert len(cancelled) == 1 and len(refund) == 1
    assert f'"order_id": "{order.order_id}"' in refund[0]
    assert f'"correlation_id": "{order.correlation_id}"' in refund[0]
    assert '"amount": "' in refund[0]
    joined = " ".join(messages)
    assert "customer@example.com" not in joined
    assert "ship_to" not in joined
