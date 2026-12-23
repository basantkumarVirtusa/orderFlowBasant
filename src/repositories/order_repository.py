import threading

from domain.errors import InvalidRequestError, NotFoundError
from domain.models import Order


class OrderRepository:
    def __init__(self) -> None:
        self._orders: dict[str, Order] = {}
        self._order_locks: dict[str, threading.RLock] = {}
        self._lock = threading.Lock()

    def add(self, order: Order) -> None:
        with self._lock:
            if order.order_id in self._orders:
                raise InvalidRequestError("duplicate order_id")
            self._orders[order.order_id] = order

    def get(self, order_id: str) -> Order:
        try:
            return self._orders[order_id]
        except KeyError as exc:
            raise NotFoundError(f"unknown order: {order_id}") from exc

    def all(self) -> tuple[Order, ...]:
        with self._lock:
            return tuple(self._orders.values())

    def lock_for(self, order_id: str) -> threading.RLock:
        """Per-order lock. Services hold it across read-check-transition-write (AC-05)."""
        self.get(order_id)
        with self._lock:
            return self._order_locks.setdefault(order_id, threading.RLock())
