"""AC-01: order intake. Creates orders in CREATED state and logs the creation."""
import uuid
from decimal import Decimal

from domain.errors import InvalidRequestError
from domain.models import Order, OrderLine, OrderState
from domain.money import to_money
from repositories.append_only_log import AppendOnlyLog, HistoryEntry
from repositories.order_repository import OrderRepository

REASON_ORDER_INTAKE = "ORDER_INTAKE"


class OrderIntakeService:
    def __init__(self, orders: OrderRepository, history: AppendOnlyLog[HistoryEntry]) -> None:
        self._orders = orders
        self._history = history

    def submit(
        self,
        customer_id: str,
        lines: list[dict],
        ship_to: dict,
        correlation_id: str | None = None,
    ) -> Order:
        if not customer_id:
            raise InvalidRequestError("customer_id is required")
        if not lines:
            raise InvalidRequestError("at least one order line is required")

        parsed = tuple(_parse_line(raw) for raw in lines)
        order = Order(
            order_id=f"ORD-{uuid.uuid4().hex[:12].upper()}",
            customer_id=customer_id,
            lines=parsed,
            ship_to=dict(ship_to),
            state=OrderState.CREATED,
            correlation_id=correlation_id or str(uuid.uuid4()),
        )
        self._orders.add(order)
        self._history.append(
            HistoryEntry(
                order_id=order.order_id,
                from_state=None,
                to_state=OrderState.CREATED,
                reason_code=REASON_ORDER_INTAKE,
                correlation_id=order.correlation_id,
            )
        )
        return order


def _parse_line(raw: dict) -> OrderLine:
    try:
        sku = raw["sku"]
        quantity = raw["quantity"]
        unit_price = raw["unit_price"]
    except (KeyError, TypeError) as exc:
        raise InvalidRequestError("each line requires sku, quantity and unit_price") from exc

    if not isinstance(sku, str) or not sku.strip():
        raise InvalidRequestError("sku must be a non-empty string")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        raise InvalidRequestError("quantity must be a positive integer")
    try:
        price: Decimal = to_money(unit_price)
    except (TypeError, ValueError) as exc:
        raise InvalidRequestError("unit_price must be a decimal string") from exc
    if price < 0:
        raise InvalidRequestError("unit_price cannot be negative")

    return OrderLine(sku=sku, quantity=quantity, unit_price=price)
