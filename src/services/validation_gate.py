"""AC-02: pre-confirmation validation gate. Moves CREATED orders to CONFIRMED or ON_HOLD."""
from dataclasses import dataclass

from domain.errors import InvalidOrderStateException
from domain.models import OrderState
from domain.state_machine import transition
from repositories.append_only_log import AppendOnlyLog, HistoryEntry
from repositories.order_repository import OrderRepository
from repositories.reference_repository import CatalogRepository

REQUIRED_ADDRESS_FIELDS = ("name", "line1", "city", "postal_code", "region")


@dataclass(frozen=True)
class ValidationResult:
    order_id: str
    failures: tuple[str, ...]
    state: OrderState


class PreConfirmationGate:
    def __init__(
        self,
        orders: OrderRepository,
        catalog: CatalogRepository,
        history: AppendOnlyLog[HistoryEntry],
    ) -> None:
        self._orders = orders
        self._catalog = catalog
        self._history = history

    def validate(self, order_id: str) -> ValidationResult:
        order = self._orders.get(order_id)
        if order.state is not OrderState.CREATED:
            raise InvalidOrderStateException("validation gate applies only to CREATED orders")

        failures: list[str] = []
        if any(not self._catalog.exists(line.sku) for line in order.lines):
            failures.append("UNKNOWN_SKU")
        if any(not str(order.ship_to.get(field, "")).strip() for field in REQUIRED_ADDRESS_FIELDS):
            failures.append("INCOMPLETE_ADDRESS")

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
        return ValidationResult(order_id=order.order_id, failures=tuple(failures), state=current)
