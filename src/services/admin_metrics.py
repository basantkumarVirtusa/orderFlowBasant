"""AC-10: admin operations metrics. Aggregates only; no order lines, ship-to data or worker IDs (NFR-03).

Capacity utilisation and SLA breaches use Decimal for percentages and integer counts for breaches.
Every computation reads the append-only logs and the order repository, and writes nothing.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable

from domain.access_policy import authorize_admin
from domain.models import OrderState, User
from domain.sla_policy import SLA_WINDOW_HOURS, is_sla_breach
from repositories.append_only_log import AppendOnlyLog, HistoryEntry, RoutingEntry
from repositories.order_repository import OrderRepository
from repositories.reference_repository import WarehouseRepository

PERCENT_QUANTUM = Decimal("0.01")


class AdminMetricsService:
    def __init__(
        self,
        orders: OrderRepository,
        history: AppendOnlyLog[HistoryEntry],
        routing_log: AppendOnlyLog[RoutingEntry],
        warehouses: WarehouseRepository,
        now: Callable[[], datetime],
    ) -> None:
        self._orders = orders
        self._history = history
        self._routing_log = routing_log
        self._warehouses = warehouses
        self._now = now

    def snapshot(self, actor: User) -> dict:
        authorize_admin(actor)
        as_of = self._now().astimezone(timezone.utc)
        today = as_of.date()

        history = self._history.entries()
        created_at: dict[str, datetime] = {}
        packed_at: dict[str, datetime] = {}
        for row in history:
            if row.to_state is OrderState.CREATED and row.order_id not in created_at:
                created_at[row.order_id] = row.occurred_at
            elif row.to_state is OrderState.PACKED:
                packed_at.setdefault(row.order_id, row.occurred_at)

        warehouse_of = self._warehouse_by_order()
        orders = self._orders.all()
        states = {order.order_id: order.state for order in orders}

        return {
            "as_of": as_of,
            "sla_window_hours": SLA_WINDOW_HOURS,
            "sla_breaches": self._sla_breaches(orders, created_at, packed_at, as_of),
            "warehouses": self._capacity(today),
            "daily_volume": self._daily_volume(states, created_at),
            "pick_pack_throughput": self._throughput(history, warehouse_of, today),
        }

    def _warehouse_by_order(self) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for entry in self._routing_log.entries():
            if entry.warehouse_id is not None:
                mapping[entry.order_id] = entry.warehouse_id
        return mapping

    def _sla_breaches(self, orders, created_at, packed_at, as_of) -> int:
        breaches = 0
        for order in orders:
            if order.state is OrderState.CANCELLED or order.order_id not in created_at:
                continue
            end = packed_at.get(order.order_id, as_of)
            if is_sla_breach(created_at[order.order_id], end):
                breaches += 1
        return breaches

    def _capacity(self, today) -> list[dict]:
        rows = []
        for warehouse in self._warehouses.all():
            assigned = sum(
                1
                for entry in self._routing_log.entries()
                if entry.warehouse_id == warehouse.warehouse_id and entry.assigned_on == today
            )
            capacity = warehouse.daily_capacity
            if capacity > 0:
                pct = (Decimal(assigned) * Decimal(100) / Decimal(capacity)).quantize(
                    PERCENT_QUANTUM, rounding=ROUND_HALF_UP
                )
            else:
                pct = Decimal("0.00")
            rows.append(
                {
                    "warehouse_id": warehouse.warehouse_id,
                    "name": warehouse.name,
                    "assigned_today": assigned,
                    "daily_capacity": capacity,
                    "utilisation_pct": pct,
                }
            )
        return rows

    @staticmethod
    def _daily_volume(states, created_at) -> dict:
        by_day: dict[str, Counter] = defaultdict(Counter)
        for order_id, when in created_at.items():
            day = when.astimezone(timezone.utc).date().isoformat()
            by_day[day][states[order_id].value] += 1
        return {day: dict(sorted(counts.items())) for day, counts in sorted(by_day.items())}

    def _throughput(self, history, warehouse_of, today) -> dict:
        totals: dict[str, dict[str, int]] = {
            warehouse.warehouse_id: {"picked": 0, "packed": 0} for warehouse in self._warehouses.all()
        }
        for row in history:
            if row.to_state not in (OrderState.PICKED, OrderState.PACKED):
                continue
            if row.occurred_at.astimezone(timezone.utc).date() != today:
                continue
            warehouse_id = warehouse_of.get(row.order_id)
            if warehouse_id not in totals:
                continue
            key = "picked" if row.to_state is OrderState.PICKED else "packed"
            totals[warehouse_id][key] += 1
        return totals
