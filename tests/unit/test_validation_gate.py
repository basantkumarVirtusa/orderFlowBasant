import pytest

from domain.errors import InvalidOrderStateException
from domain.models import OrderState


def _submit(container, ship_to, sku="SKU-1001"):
    return container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": sku, "quantity": 1, "unit_price": "5.00"}],
        ship_to=ship_to,
    )


def test_ac02_valid_order_passes_gate_and_is_confirmed(container, ship_to_east):
    order = _submit(container, ship_to_east)

    result = container.gate.validate(order.order_id)

    assert result.failures == ()
    assert result.state is OrderState.CONFIRMED
    assert order.state is OrderState.CONFIRMED


def test_ac02_unknown_sku_places_order_on_hold(container, ship_to_east):
    order = _submit(container, ship_to_east, sku="SKU-9999")

    result = container.gate.validate(order.order_id)

    assert result.state is OrderState.ON_HOLD
    assert "UNKNOWN_SKU" in result.failures


def test_ac02_incomplete_address_places_order_on_hold(container, ship_to_east):
    bad_address = dict(ship_to_east, postal_code="")
    order = _submit(container, bad_address)

    result = container.gate.validate(order.order_id)

    assert result.state is OrderState.ON_HOLD
    assert "INCOMPLETE_ADDRESS" in result.failures


def test_ac02_gate_records_transition_in_append_only_history(container, ship_to_east):
    order = _submit(container, ship_to_east)
    container.gate.validate(order.order_id)

    targets = [e.to_state for e in container.history.entries() if e.order_id == order.order_id]
    assert targets == [OrderState.CREATED, OrderState.CONFIRMED]


def test_ac02_gate_rejects_orders_not_in_created_state(container, ship_to_east):
    order = _submit(container, ship_to_east)
    container.gate.validate(order.order_id)

    with pytest.raises(InvalidOrderStateException):
        container.gate.validate(order.order_id)
