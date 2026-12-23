"""Composition root: wires repositories and services into a single process."""
from dataclasses import dataclass
from datetime import date
from typing import Callable

from domain.shipping_policy import PLACEHOLDER_RATE_TABLE, ShippingRateTable
from repositories.append_only_log import (
    AppendOnlyLog,
    HistoryEntry,
    InventoryEntry,
    RoutingEntry,
    ShippingLabelEntry,
)
from repositories.inventory_repository import InventoryRepository
from repositories.order_repository import OrderRepository
from repositories.reference_repository import CatalogRepository, UserRepository, WarehouseRepository
from repositories.seed import SeedData, build_seed_data
from services.cancellation import CancellationService
from services.order_intake import OrderIntakeService
from services.pack_service import PackService
from services.pick_service import PickService
from services.routing import RoutingService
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


def build_container(
    seed: SeedData | None = None,
    clock: Callable[[], date] | None = None,
    rate_table: ShippingRateTable = PLACEHOLDER_RATE_TABLE,
) -> Container:
    seed = seed or build_seed_data()
    clock = clock or date.today

    history: AppendOnlyLog[HistoryEntry] = AppendOnlyLog()
    inventory_ledger: AppendOnlyLog[InventoryEntry] = AppendOnlyLog()
    routing_log: AppendOnlyLog[RoutingEntry] = AppendOnlyLog()
    shipping_labels: AppendOnlyLog[ShippingLabelEntry] = AppendOnlyLog()

    orders = OrderRepository()
    inventory = InventoryRepository(inventory_ledger, seed.inventory)
    warehouses = WarehouseRepository(seed.warehouses)
    catalog = CatalogRepository(seed.skus)
    users = UserRepository(seed.users)

    router = RoutingService(warehouses, inventory, routing_log, clock)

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
        intake=OrderIntakeService(orders, history),
        gate=PreConfirmationGate(orders, catalog, history, router),
        router=router,
        picker=PickService(orders, routing_log, history),
        packer=PackService(orders, routing_log, catalog, rate_table, history, shipping_labels),
        canceller=CancellationService(orders, inventory, history),
        shipping_labels=shipping_labels,
    )
