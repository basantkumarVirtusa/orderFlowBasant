"""AC-07: pack and stubbed shipping label. Cost is fixed-point Decimal from zone and weight rules."""
import uuid
from typing import Callable

from domain.access_policy import authorize_warehouse_action
from domain.errors import InvalidOrderStateException
from domain.models import OrderState, User
from domain.shipping_policy import ShippingRateTable
from domain.state_machine import transition
from repositories.append_only_log import (
    AppendOnlyLog,
    HistoryEntry,
    RoutingEntry,
    ShippingLabelEntry,
)
from repositories.order_repository import OrderRepository
from repositories.reference_repository import CatalogRepository
from services.routing import assigned_warehouse
from services.structured_log import log_event

REASON_LABEL_GENERATED = "SHIPPING_LABEL_GENERATED"


def new_tracking_id() -> str:
    """Stub carrier tracking identifier. Replace with the carrier integration later."""
    return f"TRK-{uuid.uuid4().hex[:12].upper()}"


class PackService:
    def __init__(
        self,
        orders: OrderRepository,
        routing_log: AppendOnlyLog[RoutingEntry],
        catalog: CatalogRepository,
        rates: ShippingRateTable,
        history: AppendOnlyLog[HistoryEntry],
        labels: AppendOnlyLog[ShippingLabelEntry],
        tracking_ids: Callable[[], str] = new_tracking_id,
    ) -> None:
        self._orders = orders
        self._routing_log = routing_log
        self._catalog = catalog
        self._rates = rates
        self._history = history
        self._labels = labels
        self._tracking_ids = tracking_ids

    def pack(self, actor: User, order_id: str) -> ShippingLabelEntry:
        with self._orders.lock_for(order_id):
            order = self._orders.get(order_id)
            authorize_warehouse_action(actor, assigned_warehouse(self._routing_log, order_id))
            if order.state is not OrderState.PICKED:
                raise InvalidOrderStateException("pack applies only to PICKED orders")

            region = order.ship_to.get("region")
            weight = sum(self._catalog.get(line.sku).weight_grams * line.quantity for line in order.lines)
            cost = self._rates.cost(region, weight)
            previous, current = transition(order, OrderState.PACKED)

            label = ShippingLabelEntry(
                order_id=order.order_id,
                tracking_id=self._tracking_ids(),
                zone=self._rates.zone_for(region),
                weight_grams=weight,
                shipping_cost=cost,
                correlation_id=order.correlation_id,
            )
            self._labels.append(label)
            self._history.append(
                HistoryEntry(
                    order_id=order.order_id,
                    from_state=previous,
                    to_state=current,
                    reason_code=REASON_LABEL_GENERATED,
                    correlation_id=order.correlation_id,
                )
            )
        log_event(
            "order_packed",
            order.correlation_id,
            order.order_id,
            tracking_id=label.tracking_id,
            zone=label.zone,
            shipping_cost=str(cost),
        )
        return label
