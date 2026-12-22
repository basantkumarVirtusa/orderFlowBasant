from decimal import Decimal

from domain.models import Role
from repositories.seed import build_seed_data


def test_seed_contains_warehouses_skus_and_all_roles():
    seed = build_seed_data()

    assert len(seed.warehouses) >= 2
    assert len(seed.skus) >= 2
    roles = {u.role for u in seed.users}
    assert {Role.CUSTOMER, Role.WAREHOUSE_WORKER, Role.ADMIN} <= roles


def test_seed_inventory_is_never_negative():
    seed = build_seed_data()

    assert all(on_hand >= 0 for _, _, on_hand in seed.inventory)


def test_seed_warehouse_worker_is_assigned_to_a_warehouse():
    seed = build_seed_data()
    worker = next(u for u in seed.users if u.role is Role.WAREHOUSE_WORKER)

    warehouse_ids = {w.warehouse_id for w in seed.warehouses}
    assert worker.warehouse_id in warehouse_ids


def test_seed_skus_have_fixed_point_prices():
    seed = build_seed_data()

    assert all(isinstance(sku.reference_price, Decimal) for sku in seed.skus)
