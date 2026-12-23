"""AC-06: warehouse pick workflow and warehouse-scoped worker boundary (NFR-04)."""
import pytest

from domain.errors import InvalidOrderStateException, InvalidRequestError, PartialPickException, PermissionDeniedError
from domain.models import OrderState, Role, User


def _routed(container, ship_to, lines):
    order = container.intake.submit(customer_id="cust-001", lines=lines, ship_to=ship_to)
    container.gate.validate(order.order_id)
    return order


# Single line so the order routes to WH-EAST (SKU-2002 has no EAST stock in the seed).
LINES = [{"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}]


def test_ac06_worker_of_assigned_warehouse_marks_confirmed_order_picked(container, ship_to_east):
    order = _routed(container, ship_to_east, LINES)
    worker = container.users.get("wh-worker-east-01")

    state = container.picker.pick(worker, order.order_id, [("SKU-1001", 2)])

    assert state is OrderState.PICKED
    assert order.state is OrderState.PICKED


def test_ac06_partial_pick_raises_partial_pick_exception_and_keeps_confirmed(container, ship_to_east):
    order = _routed(container, ship_to_east, LINES)
    worker = container.users.get("wh-worker-east-01")
    history_before = len(container.history.entries())

    with pytest.raises(PartialPickException):
        container.picker.pick(worker, order.order_id, [("SKU-1001", 1)])

    assert order.state is OrderState.CONFIRMED
    assert len(container.history.entries()) == history_before


def test_ac06_worker_from_other_warehouse_cannot_pick(container, ship_to_east):
    order = _routed(container, ship_to_east, LINES)
    west_worker = User("wh-worker-west-01", Role.WAREHOUSE_WORKER, warehouse_id="WH-WEST")

    with pytest.raises(PermissionDeniedError):
        container.picker.pick(west_worker, order.order_id, [("SKU-1001", 2)])

    assert order.state is OrderState.CONFIRMED


@pytest.mark.parametrize("role", [Role.CUSTOMER, Role.ADMIN])
def test_ac06_non_worker_roles_cannot_pick(container, ship_to_east, role):
    order = _routed(container, ship_to_east, LINES)
    actor = User("someone", role, warehouse_id="WH-EAST")

    with pytest.raises(PermissionDeniedError):
        container.picker.pick(actor, order.order_id, [("SKU-1001", 2)])


def test_ac06_over_pick_is_rejected_as_invalid_request(container, ship_to_east):
    order = _routed(container, ship_to_east, LINES)
    worker = container.users.get("wh-worker-east-01")

    with pytest.raises(InvalidRequestError):
        container.picker.pick(worker, order.order_id, [("SKU-1001", 5)])

    assert order.state is OrderState.CONFIRMED


def test_ac06_pick_requires_confirmed_state(container, ship_to_east):
    order = _routed(container, ship_to_east, LINES)
    worker = container.users.get("wh-worker-east-01")
    container.canceller.cancel(order.order_id)

    with pytest.raises(InvalidOrderStateException):
        container.picker.pick(worker, order.order_id, [("SKU-1001", 2)])
