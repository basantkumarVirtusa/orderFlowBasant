"""AC-03: rule-driven warehouse routing.

Rules, applied in order:
1. Capacity: a warehouse whose assignments for the day have reached daily_capacity is excluded.
2. Stock: a warehouse must hold every requested SKU quantity. Reservation is all-or-nothing.
3. Proximity: a warehouse in the ship-to region ranks ahead of out-of-region fallbacks.
Every decision, including no eligible warehouse, is appended to the routing log with a reason code.

Routing does not run on its own. PreConfirmationGate calls allocate() inside the per-order lock as
part of the CREATED -> CONFIRMED transition (AC-05), so stock is deducted only when an order confirms.
"""
from dataclasses import dataclass
from datetime import date
from typing import Callable

from domain.errors import InsufficientStockError, InvalidOrderStateException
from domain.models import Order
from repositories.append_only_log import AppendOnlyLog, RoutingEntry
from repositories.inventory_repository import InventoryRepository
from repositories.reference_repository import WarehouseRepository

REASON_PROXIMITY_MATCH = "PROXIMITY_STOCK_MATCH"
REASON_FALLBACK = "STOCK_FALLBACK_OUT_OF_REGION"
REASON_NO_ELIGIBLE = "NO_ELIGIBLE_WAREHOUSE"


@dataclass(frozen=True)
class RoutingDecision:
    order_id: str
    warehouse_id: str | None
    reason_code: str


def assigned_warehouse(routing_log: AppendOnlyLog[RoutingEntry], order_id: str) -> str | None:
    assigned = None
    for entry in routing_log.entries():
        if entry.order_id == order_id and entry.warehouse_id is not None:
            assigned = entry.warehouse_id
    return assigned


class RoutingService:
    def __init__(
        self,
        warehouses: WarehouseRepository,
        inventory: InventoryRepository,
        routing_log: AppendOnlyLog[RoutingEntry],
        clock: Callable[[], date],
    ) -> None:
        self._warehouses = warehouses
        self._inventory = inventory
        self._routing_log = routing_log
        self._clock = clock

    def allocate(self, order: Order) -> RoutingDecision:
        """Pick a warehouse and reserve stock for a CREATED order.

        Caller contract: the order lock is held and the order state has been checked. This method
        does not take the lock itself, so the gate can make validation, reservation and the
        CONFIRMED transition one atomic step.
        """
        order_id = order.order_id
        if any(entry.order_id == order_id for entry in self._routing_log.entries()):
            raise InvalidOrderStateException("order has already been routed")

        today = self._clock()
        region = order.ship_to.get("region")
        requirements = [(line.sku, line.quantity) for line in order.lines]

        candidates = []
        for warehouse in self._warehouses.all():
            if self._assigned_count(warehouse.warehouse_id, today) >= warehouse.daily_capacity:
                continue
            in_region = warehouse.region == region
            candidates.append((0 if in_region else 1, warehouse.warehouse_id, in_region))

        for _rank, warehouse_id, in_region in sorted(candidates):
            try:
                self._inventory.reserve(warehouse_id, requirements, order_id)
            except InsufficientStockError:
                continue
            reason = REASON_PROXIMITY_MATCH if in_region else REASON_FALLBACK
            self._routing_log.append(RoutingEntry(order_id, warehouse_id, reason, today))
            return RoutingDecision(order_id, warehouse_id, reason)

        self._routing_log.append(RoutingEntry(order_id, None, REASON_NO_ELIGIBLE, today))
        return RoutingDecision(order_id, None, REASON_NO_ELIGIBLE)

    def _assigned_count(self, warehouse_id: str, day: date) -> int:
        return sum(
            1
            for entry in self._routing_log.entries()
            if entry.warehouse_id == warehouse_id and entry.assigned_on == day
        )
