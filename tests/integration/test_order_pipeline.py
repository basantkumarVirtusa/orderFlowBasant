from domain.models import OrderState


def test_ac01_ac02_ac03_end_to_end_intake_gate_routing(container, ship_to_east):
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-1001", "quantity": 2, "unit_price": "19.99"}],
        ship_to=ship_to_east,
    )

    gate_result = container.gate.validate(order.order_id)
    decision = container.router.route(order.order_id)

    assert gate_result.state is OrderState.CONFIRMED
    assert decision.warehouse_id == "WH-EAST"
    assert container.routing_log.entries()[-1].order_id == order.order_id
    assert all(e.order_id == order.order_id for e in container.history.entries()[-2:])


def test_ac02_invalid_order_never_reaches_routing_stock(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = container.intake.submit(
        customer_id="cust-001",
        lines=[{"sku": "SKU-9999", "quantity": 2, "unit_price": "1.00"}],
        ship_to=ship_to_east,
    )

    container.gate.validate(order.order_id)

    assert order.state is OrderState.ON_HOLD
    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before
