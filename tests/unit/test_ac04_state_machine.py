"""AC-04: order lifecycle state machine."""

import pytest

from domain.errors import InvalidOrderStateException
from domain.models import Order, OrderState
from domain.state_machine import transition

S = OrderState


def _order(state: S) -> Order:
    return Order(
        order_id="ORD-TEST",
        customer_id="cust-001",
        lines=(),
        ship_to={},
        state=state,
        correlation_id="corr-test",
    )


def test_ac04_lifecycle_path_advances_in_contract_order():
    order = _order(S.CREATED)
    path = [S.CONFIRMED, S.PICKED, S.PACKED, S.SHIPPED, S.OUT_FOR_DELIVERY, S.DELIVERED]

    for target in path:
        transition(order, target)

    assert order.state is S.DELIVERED


def test_ac04_delivered_order_may_initiate_return():
    order = _order(S.DELIVERED)

    transition(order, S.RETURN_INITIATED)

    assert order.state is S.RETURN_INITIATED


@pytest.mark.parametrize(
    "current, target",
    [
        (S.CREATED, S.PICKED),
        (S.CREATED, S.SHIPPED),
        (S.CONFIRMED, S.PACKED),
        (S.PICKED, S.CONFIRMED),
        (S.PACKED, S.CANCELLED),
        (S.OUT_FOR_DELIVERY, S.RETURN_INITIATED),
        (S.CANCELLED, S.CONFIRMED),
    ],
)
def test_ac04_invalid_transition_raises_and_leaves_state_unchanged(current, target):
    order = _order(current)

    with pytest.raises(InvalidOrderStateException):
        transition(order, target)

    assert order.state is current


@pytest.mark.parametrize("current", [S.CREATED, S.ON_HOLD, S.CONFIRMED, S.PICKED])
def test_ac04_cancellation_allowed_from_any_state_before_packed(current):
    order = _order(current)

    transition(order, S.CANCELLED)

    assert order.state is S.CANCELLED


@pytest.mark.parametrize(
    "current", [S.PACKED, S.SHIPPED, S.OUT_FOR_DELIVERY, S.DELIVERED, S.RETURN_INITIATED]
)
def test_ac04_cancellation_refused_from_packed_or_later(current):
    order = _order(current)

    with pytest.raises(InvalidOrderStateException):
        transition(order, S.CANCELLED)

    assert order.state is current


@pytest.mark.parametrize(
    "current, target",
    [
        (S.SHIPPED, S.CONFIRMED),
        (S.SHIPPED, S.CANCELLED),
        (S.OUT_FOR_DELIVERY, S.CANCELLED),
        (S.DELIVERED, S.CANCELLED),
        (S.RETURN_INITIATED, S.DELIVERED),
    ],
)
def test_ac04_shipped_orders_cannot_be_mutated(current, target):
    order = _order(current)

    with pytest.raises(InvalidOrderStateException, match="cannot be mutated"):
        transition(order, target)

    assert order.state is current


def test_ac04_transition_is_the_only_state_writer_for_valid_moves():
    order = _order(S.CREATED)

    previous, current = transition(order, S.CONFIRMED)

    assert (previous, current) == (S.CREATED, S.CONFIRMED)
