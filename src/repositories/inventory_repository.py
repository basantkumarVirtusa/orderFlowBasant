"""Sole writer of on-hand inventory. Reservations are all-or-nothing and never go negative (AC-05)."""
import threading
from collections import defaultdict
from typing import Iterable

from domain.errors import InsufficientStockError
from repositories.append_only_log import AppendOnlyLog, InventoryEntry

ORDER_RESERVATION = "ORDER_RESERVATION"


class InventoryRepository:
    def __init__(
        self,
        ledger: AppendOnlyLog[InventoryEntry],
        seed_rows: Iterable[tuple[str, str, int]] = (),
    ) -> None:
        self._ledger = ledger
        self._lock = threading.Lock()
        self._on_hand: dict[tuple[str, str], int] = {}
        for warehouse_id, sku, quantity in seed_rows:
            if quantity < 0:
                raise ValueError("on-hand inventory cannot be negative")
            self._on_hand[(warehouse_id, sku)] = quantity

    def on_hand(self, warehouse_id: str, sku: str) -> int:
        with self._lock:
            return self._on_hand.get((warehouse_id, sku), 0)

    def reserve(
        self,
        warehouse_id: str,
        requirements: Iterable[tuple[str, int]],
        order_id: str,
    ) -> None:
        needed: dict[str, int] = defaultdict(int)
        for sku, quantity in requirements:
            if quantity <= 0:
                raise ValueError("reservation quantity must be positive")
            needed[sku] += quantity

        with self._lock:
            for sku, quantity in needed.items():
                if self._on_hand.get((warehouse_id, sku), 0) < quantity:
                    raise InsufficientStockError(
                        f"insufficient stock for {sku} at {warehouse_id}"
                    )
            for sku, quantity in needed.items():
                self._on_hand[(warehouse_id, sku)] -= quantity
                self._ledger.append(
                    InventoryEntry(order_id, warehouse_id, sku, -quantity, ORDER_RESERVATION)
                )
