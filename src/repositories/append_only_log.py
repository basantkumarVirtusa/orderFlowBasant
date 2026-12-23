"""Append-only log (NFR-02). Exposes no update or delete operation."""
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Generic, TypeVar

from domain.models import OrderState

T = TypeVar("T")


def utc_now() -> datetime:
    """Timezone-aware UTC timestamp for append-only records (AC-09.1)."""
    return datetime.now(timezone.utc)


class AppendOnlyLog(Generic[T]):
    def __init__(self) -> None:
        self._entries: list[T] = []
        self._lock = threading.Lock()

    def append(self, entry: T) -> None:
        with self._lock:
            self._entries.append(entry)

    def entries(self) -> tuple[T, ...]:
        with self._lock:
            return tuple(self._entries)


@dataclass(frozen=True)
class HistoryEntry:
    order_id: str
    from_state: OrderState | None
    to_state: OrderState
    reason_code: str
    correlation_id: str
    occurred_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True)
class RefundEntry:
    """AC-08.4/AC-08.5: immutable stubbed refund record (NFR-01 Decimal, NFR-02 append-only)."""

    order_id: str
    amount: Decimal
    currency: str
    reason_code: str
    correlation_id: str
    occurred_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True)
class InventoryEntry:
    order_id: str
    warehouse_id: str
    sku: str
    delta: int
    reason_code: str


@dataclass(frozen=True)
class ShippingLabelEntry:
    order_id: str
    tracking_id: str
    zone: str
    weight_grams: int
    shipping_cost: Decimal
    correlation_id: str


@dataclass(frozen=True)
class RoutingEntry:
    order_id: str
    warehouse_id: str | None
    reason_code: str
    assigned_on: date
