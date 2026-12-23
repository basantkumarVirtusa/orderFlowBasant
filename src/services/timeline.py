"""AC-09: order-status timeline with UTC timestamps, assigned warehouse, and tracking_id once PACKED.

The view returns no ship-to data and no worker identifiers (NFR-03). Access is checked before any
timeline data is assembled (NFR-04).
"""
from dataclasses import dataclass
from datetime import datetime

from domain.access_policy import authorize_order_view
from domain.models import OrderState, User
from repositories.append_only_log import AppendOnlyLog, HistoryEntry, RoutingEntry, ShippingLabelEntry
from repositories.order_repository import OrderRepository
from repositories.reference_repository import WarehouseRepository
from services.routing import assigned_warehouse


@dataclass(frozen=True)
class TimelineEvent:
    from_state: OrderState | None
    to_state: OrderState
    reason_code: str
    occurred_at: datetime


@dataclass(frozen=True)
class WarehouseSummary:
    warehouse_id: str
    name: str


@dataclass(frozen=True)
class OrderTimeline:
    order_id: str
    current_state: OrderState
    warehouse: WarehouseSummary | None
    tracking_id: str | None
    events: tuple[TimelineEvent, ...]


class OrderTimelineService:
    def __init__(
        self,
        orders: OrderRepository,
        history: AppendOnlyLog[HistoryEntry],
        routing_log: AppendOnlyLog[RoutingEntry],
        labels: AppendOnlyLog[ShippingLabelEntry],
        warehouses: WarehouseRepository,
    ) -> None:
        self._orders = orders
        self._history = history
        self._routing_log = routing_log
        self._labels = labels
        self._warehouses = warehouses

    def get(self, actor: User, order_id: str) -> OrderTimeline:
        order = self._orders.get(order_id)
        warehouse_id = assigned_warehouse(self._routing_log, order_id)
        authorize_order_view(actor, order.customer_id, warehouse_id)

        rows = [h for h in self._history.entries() if h.order_id == order_id]
        rows.sort(key=lambda h: h.occurred_at)  # stable: equal timestamps keep recorded order
        events = tuple(
            TimelineEvent(h.from_state, h.to_state, h.reason_code, h.occurred_at) for h in rows
        )

        warehouse = None
        if warehouse_id is not None:
            found = self._warehouses.get(warehouse_id)
            warehouse = WarehouseSummary(found.warehouse_id, found.name)

        tracking_id = next(
            (label.tracking_id for label in self._labels.entries() if label.order_id == order_id),
            None,
        )
        return OrderTimeline(
            order_id=order.order_id,
            current_state=order.state,
            warehouse=warehouse,
            tracking_id=tracking_id,
            events=events,
        )
