"""AC-02 and AC-05: pre-confirmation validation gate.

The gate is the only writer of the CREATED -> CONFIRMED transition. Under the per-order lock it:
validates the order, routes it and reserves stock (AC-03), then transitions. Stock is deducted only
when an order confirms. If no warehouse can cover the order, the order moves to ON_HOLD and no
stock is reserved.
"""
from dataclasses import dataclass

from domain.errors import InvalidOrderStateException
from domain.models import OrderState
from domain.state_machine import transition
from repositories.append_only_log import AppendOnlyLog, HistoryEntry
from repositories.order_repository import OrderRepository
from repositories.reference_repository import CatalogRepository
from services.routing import REASON_NO_ELIGIBLE, RoutingService

REQUIRED_ADDRESS_FIELDS = ("name", "line1", "city", "postal_code", "region")


@dataclass(frozen=True)
class ValidationResult:
    order_id: str
    failures: tuple[str, ...]
    state: OrderState
    warehouse_id: str | None = None
    routing_reason: str | None = None


class PreConfirmationGate:
    def __init__(
        self,
        orders: OrderRepository,
        catalog: CatalogRepository,
        history: AppendOnlyLog[HistoryEntry],
        router: RoutingService,
    ) -> None:
        self._orders = orders
        self._catalog = catalog
        self._history = history
        self._router = router

    def validate(self, order_id: str) -> ValidationResult:
        with self._orders.lock_for(order_id):
            order = self._orders.get(order_id)
            if order.state is not OrderState.CREATED:
                raise InvalidOrderStateException("validation gate applies only to CREATED orders")

            failures: list[str] = []
            if any(not self._catalog.exists(line.sku) for line in order.lines):
                failures.append("UNKNOWN_SKU")
            if any(not str(order.ship_to.get(field, "")).strip() for field in REQUIRED_ADDRESS_FIELDS):
                failures.append("INCOMPLETE_ADDRESS")

            warehouse_id = None
            routing_reason = None
            if not failures:
                decision = self._router.allocate(order)
                warehouse_id = decision.warehouse_id
                routing_reason = decision.reason_code
                if warehouse_id is None or routing_reason == REASON_NO_ELIGIBLE:
                    failures.append(REASON_NO_ELIGIBLE)

            passed = not failures
            target = OrderState.CONFIRMED if passed else OrderState.ON_HOLD
            reason = "VALIDATION_PASSED" if passed else "VALIDATION_FAILED"
            previous, current = transition(order, target)
            self._history.append(
                HistoryEntry(
                    order_id=order.order_id,
                    from_state=previous,
                    to_state=current,
                    reason_code=reason,
                    correlation_id=order.correlation_id,
                )
            )
        return ValidationResult(
            order_id=order.order_id,
            failures=tuple(failures),
            state=current,
            warehouse_id=warehouse_id if passed else None,
            routing_reason=routing_reason,
        )
