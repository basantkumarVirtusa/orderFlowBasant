"""AC-04/AC-05: cancellation from any state before PACKED. Reserved stock is restored."""
from domain.models import OrderState
from domain.state_machine import transition
from repositories.append_only_log import AppendOnlyLog, HistoryEntry
from repositories.inventory_repository import InventoryRepository
from repositories.order_repository import OrderRepository
from services.structured_log import log_event

REASON_CANCELLED = "ORDER_CANCELLED"


class CancellationService:
    def __init__(
        self,
        orders: OrderRepository,
        inventory: InventoryRepository,
        history: AppendOnlyLog[HistoryEntry],
    ) -> None:
        self._orders = orders
        self._inventory = inventory
        self._history = history

    def cancel(self, order_id: str) -> OrderState:
        with self._orders.lock_for(order_id):
            order = self._orders.get(order_id)
            previous, current = transition(order, OrderState.CANCELLED)
            self._inventory.release(order_id)
            self._history.append(
                HistoryEntry(
                    order_id=order.order_id,
                    from_state=previous,
                    to_state=current,
                    reason_code=REASON_CANCELLED,
                    correlation_id=order.correlation_id,
                )
            )
        log_event("order_cancelled", order.correlation_id, order.order_id)
        return current
