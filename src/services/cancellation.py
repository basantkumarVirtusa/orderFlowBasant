"""AC-04, AC-05, AC-08: cancellation strictly before PACKED.

Under the per-order lock, the service validates the transition first (pure check), restores reserved
stock, then applies the state change and appends the history and refund records. Validation happens
before any side effect, so a refused cancellation leaves inventory, history and refunds untouched.
"""
from dataclasses import dataclass

from domain.access_policy import authorize_cancellation
from domain.errors import InvalidOrderStateException
from domain.models import OrderState, User
from domain.refund_policy import REFUND_CURRENCY, stub_refund_amount
from domain.state_machine import CANCELLABLE_STATES, can_transition, transition
from repositories.append_only_log import AppendOnlyLog, HistoryEntry, RefundEntry
from repositories.inventory_repository import InventoryRepository
from repositories.order_repository import OrderRepository
from services.structured_log import log_event

REASON_CANCELLED = "ORDER_CANCELLED"
REASON_REFUND_ISSUED = "STUB_REFUND_ISSUED"


@dataclass(frozen=True)
class CancellationResult:
    order_id: str
    state: OrderState
    refund: RefundEntry


class CancellationService:
    def __init__(
        self,
        orders: OrderRepository,
        inventory: InventoryRepository,
        history: AppendOnlyLog[HistoryEntry],
        refunds: AppendOnlyLog[RefundEntry],
    ) -> None:
        self._orders = orders
        self._inventory = inventory
        self._history = history
        self._refunds = refunds

    def cancel_as(self, actor: User, order_id: str) -> CancellationResult:
        """Customer-facing cancellation with the AC-08.6 ownership and role check."""
        order = self._orders.get(order_id)
        authorize_cancellation(actor, order.customer_id)
        return self._cancel(order_id)

    def cancel(self, order_id: str) -> OrderState:
        """System-level cancellation without an actor. Used by internal flows and tests."""
        return self._cancel(order_id).state

    def _cancel(self, order_id: str) -> CancellationResult:
        with self._orders.lock_for(order_id):
            order = self._orders.get(order_id)
            if order.state not in CANCELLABLE_STATES or not can_transition(order.state, OrderState.CANCELLED):
                raise InvalidOrderStateException(
                    f"order in state {order.state.value} can no longer be cancelled"
                )
            self._inventory.release(order_id)
            previous, current = transition(order, OrderState.CANCELLED)
            amount = stub_refund_amount(order)
            refund = RefundEntry(
                order_id=order.order_id,
                amount=amount,
                currency=REFUND_CURRENCY,
                reason_code=REASON_REFUND_ISSUED,
                correlation_id=order.correlation_id,
            )
            self._history.append(
                HistoryEntry(
                    order_id=order.order_id,
                    from_state=previous,
                    to_state=current,
                    reason_code=REASON_CANCELLED,
                    correlation_id=order.correlation_id,
                )
            )
            self._refunds.append(refund)
        log_event("order_cancelled", order.correlation_id, order.order_id)
        log_event(
            "order_refund_issued",
            order.correlation_id,
            order.order_id,
            amount=str(amount),
            currency=REFUND_CURRENCY,
        )
        return CancellationResult(order_id=order.order_id, state=current, refund=refund)
