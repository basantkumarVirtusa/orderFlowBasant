"""Composition root: wires repositories and services into a single process."""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Callable

from domain.shipping_policy import PLACEHOLDER_RATE_TABLE, ShippingRateTable
from repositories.append_only_log import (
    AppendOnlyLog,
    HistoryEntry,
    InventoryEntry,
    RefundEntry,
    RoutingEntry,
    ShippingLabelEntry,
)
from repositories.inventory_repository import InventoryRepository
from repositories.order_repository import OrderRepository
from repositories.reference_repository import CatalogRepository, UserRepository, WarehouseRepository
from repositories.seed import SeedData, build_seed_data
from services.admin_metrics import AdminMetricsService
from services.cancellation import CancellationService
from services.identity import IdentityService
from services.order_intake import OrderIntakeService
from services.order_submission import OrderSubmissionService
from services.pack_service import PackService
from services.pick_service import PickService
from services.routing import RoutingService
from services.timeline import OrderTimelineService
from services.validation_gate import PreConfirmationGate


@dataclass(frozen=True)
class Container:
    seed: SeedData
    orders: OrderRepository
    inventory: InventoryRepository
    warehouses: WarehouseRepository
    catalog: CatalogRepository
    users: UserRepository
    history: AppendOnlyLog[HistoryEntry]
    inventory_ledger: AppendOnlyLog[InventoryEntry]
    routing_log: AppendOnlyLog[RoutingEntry]
    intake: OrderIntakeService
    gate: PreConfirmationGate
    router: RoutingService
    picker: PickService
    packer: PackService
    canceller: CancellationService
    shipping_labels: AppendOnlyLog[ShippingLabelEntry]
    refunds: AppendOnlyLog[RefundEntry]
    identity: IdentityService
    submission: OrderSubmissionService
    timeline: OrderTimelineService
    metrics: AdminMetricsService


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def build_container(
    seed: SeedData | None = None,
    clock: Callable[[], date] | None = None,
    rate_table: ShippingRateTable = PLACEHOLDER_RATE_TABLE,
    now: Callable[[], datetime] | None = None,
) -> Container:
    seed = seed or build_seed_data()
    clock = clock or date.today
    now = now or _utc_now

    history: AppendOnlyLog[HistoryEntry] = AppendOnlyLog()
    inventory_ledger: AppendOnlyLog[InventoryEntry] = AppendOnlyLog()
    routing_log: AppendOnlyLog[RoutingEntry] = AppendOnlyLog()
    shipping_labels: AppendOnlyLog[ShippingLabelEntry] = AppendOnlyLog()
    refunds: AppendOnlyLog[RefundEntry] = AppendOnlyLog()

    orders = OrderRepository()
    inventory = InventoryRepository(inventory_ledger, seed.inventory)
    warehouses = WarehouseRepository(seed.warehouses)
    catalog = CatalogRepository(seed.skus)
    users = UserRepository(seed.users)

    router = RoutingService(warehouses, inventory, routing_log, clock)
    intake = OrderIntakeService(orders, history)
    gate = PreConfirmationGate(orders, catalog, history, router)

    return Container(
        seed=seed,
        orders=orders,
        inventory=inventory,
        warehouses=warehouses,
        catalog=catalog,
        users=users,
        history=history,
        inventory_ledger=inventory_ledger,
        routing_log=routing_log,
        intake=intake,
        gate=gate,
        router=router,
        picker=PickService(orders, routing_log, history),
        packer=PackService(orders, routing_log, catalog, rate_table, history, shipping_labels),
        canceller=CancellationService(orders, inventory, history, refunds),
        shipping_labels=shipping_labels,
        refunds=refunds,
        identity=IdentityService(users),
        submission=OrderSubmissionService(intake, gate),
        timeline=OrderTimelineService(orders, history, routing_log, shipping_labels, warehouses),
        metrics=AdminMetricsService(orders, history, routing_log, warehouses, now),
    )
