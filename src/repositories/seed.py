"""Synthetic seed data for local runs and tests. Contains no real customer data."""
from dataclasses import dataclass
from decimal import Decimal

from domain.models import Role, Sku, User, Warehouse


@dataclass(frozen=True)
class SeedData:
    warehouses: tuple[Warehouse, ...]
    skus: tuple[Sku, ...]
    inventory: tuple[tuple[str, str, int], ...]
    users: tuple[User, ...]


def build_seed_data() -> SeedData:
    return SeedData(
        warehouses=(
            Warehouse("WH-EAST", "East Synthetic DC", "EAST", daily_capacity=50),
            Warehouse("WH-WEST", "West Synthetic DC", "WEST", daily_capacity=50),
        ),
        skus=(
            # weight_grams is a PLACEHOLDER for local runs and tests (see shipping_policy.py).
            Sku("SKU-1001", "Synthetic Widget", Decimal("19.99"), weight_grams=800),
            Sku("SKU-2002", "Synthetic Gadget", Decimal("5.00"), weight_grams=250),
        ),
        inventory=(
            ("WH-EAST", "SKU-1001", 10),
            ("WH-EAST", "SKU-2002", 0),
            ("WH-WEST", "SKU-1001", 5),
            ("WH-WEST", "SKU-2002", 20),
        ),
        users=(
            User("cust-001", Role.CUSTOMER, warehouse_id=None),
            User("cust-002", Role.CUSTOMER, warehouse_id=None),
            User("wh-worker-east-01", Role.WAREHOUSE_WORKER, warehouse_id="WH-EAST"),
            User("admin-001", Role.ADMIN, warehouse_id=None),
        ),
    )
