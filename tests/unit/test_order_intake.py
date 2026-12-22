from decimal import Decimal

import pytest

from domain.errors import InvalidRequestError
from domain.models import OrderState


def _line(**overrides):
    base = {"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}
    base.update(overrides)
    return base


def test_ac01_submit_creates_order_in_created_state_with_fixed_point_total(container, ship_to_east):
    order = container.intake.submit(
        customer_id="cust-001", lines=[_line()], ship_to=ship_to_east
    )

    assert order.state is OrderState.CREATED
    assert order.order_id.startswith("ORD-")
    assert order.total == Decimal("39.98")
    assert order.correlation_id


def test_ac01_intake_appends_creation_history_without_pii(container, ship_to_east):
    order = container.intake.submit(
        customer_id="cust-001", lines=[_line()], ship_to=ship_to_east
    )

    entries = [e for e in container.history.entries() if e.order_id == order.order_id]
    assert len(entries) == 1
    assert entries[0].from_state is None
    assert entries[0].to_state is OrderState.CREATED
    rendered = repr(entries[0])
    assert "customer@example.com" not in rendered
    assert "+15550000001" not in rendered


def test_ac01_rejects_empty_order_lines(container, ship_to_east):
    with pytest.raises(InvalidRequestError):
        container.intake.submit(customer_id="cust-001", lines=[], ship_to=ship_to_east)


def test_ac01_rejects_non_positive_quantity(container, ship_to_east):
    with pytest.raises(InvalidRequestError):
        container.intake.submit(
            customer_id="cust-001", lines=[_line(quantity=0)], ship_to=ship_to_east
        )


def test_ac01_rejects_float_unit_price(container, ship_to_east):
    with pytest.raises(InvalidRequestError):
        container.intake.submit(
            customer_id="cust-001", lines=[_line(unit_price=19.99)], ship_to=ship_to_east
        )
