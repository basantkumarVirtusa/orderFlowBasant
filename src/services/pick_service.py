"""AC-06: warehouse pick. Only a worker of the assigned warehouse may mark a CONFIRMED order PICKED."""
from typing import Iterable

from domain.access_policy import authorize_warehouse_action
from domain.errors import InvalidOrderStateException, PartialPickException
from domain.models import OrderState, User
from domain.pick_policy import verify_complete_pick
from domain.state_machine import transition
from repositories.append_only_log import AppendOnlyLog, HistoryEntry, RoutingEntry
from repositories.order_repository import OrderRepository
from services.routing import assigned_warehouse
from services.structured_log import log_event

REASON_PICK_COMPLETED = "PICK_COMPLETED"


class PickService:
    def __init__(
        self,
        orders: OrderRepository,
        routing_log: AppendOnlyLog[RoutingEntry],
        history: AppendOnlyLog[HistoryEntry],
    ) -> None:
        self._orders = orders
        self._routing_log = routing_log
        self._history = history

    def pick(self, actor: User, order_id: str, collected: Iterable[tuple[str, int]]) -> OrderState:
        collected = tuple(collected)
        with self._orders.lock_for(order_id):
            order = self._orders.get(order_id)
            authorize_warehouse_action(actor, assigned_warehouse(self._routing_log, order_id))
            if order.state is not OrderState.CONFIRMED:
                raise InvalidOrderStateException("pick applies only to CONFIRMED orders")
            try:
                verify_complete_pick(order.lines, collected)
            except PartialPickException:
                log_event("order_pick_partial", order.correlation_id, order.order_id)
                raise
            previous, current = transition(order, OrderState.PICKED)
            self._history.append(
                HistoryEntry(
                    order_id=order.order_id,
                    from_state=previous,
                    to_state=current,
                    reason_code=REASON_PICK_COMPLETED,
                    correlation_id=order.correlation_id,
                )
            )
        log_event("order_picked", order.correlation_id, order.order_id)
        return current
