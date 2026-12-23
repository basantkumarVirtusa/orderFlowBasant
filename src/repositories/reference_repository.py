"""Read-mostly reference data: warehouses, SKU catalog, and users."""
from domain.errors import NotFoundError
from domain.models import Sku, User, Warehouse


class WarehouseRepository:
    def __init__(self, warehouses: tuple[Warehouse, ...]) -> None:
        self._warehouses = tuple(warehouses)

    def all(self) -> tuple[Warehouse, ...]:
        return self._warehouses

    def get(self, warehouse_id: str) -> Warehouse:
        for warehouse in self._warehouses:
            if warehouse.warehouse_id == warehouse_id:
                return warehouse
        raise NotFoundError(f"unknown warehouse: {warehouse_id}")


class CatalogRepository:
    def __init__(self, skus: tuple[Sku, ...]) -> None:
        self._skus = {sku.sku: sku for sku in skus}

    def exists(self, sku: str) -> bool:
        return sku in self._skus

    def get(self, sku: str) -> Sku:
        try:
            return self._skus[sku]
        except KeyError as exc:
            raise NotFoundError(f"unknown sku: {sku}") from exc


class UserRepository:
    def __init__(self, users: tuple[User, ...]) -> None:
        self._users = {user.user_id: user for user in users}

    def get(self, user_id: str) -> User:
        try:
            return self._users[user_id]
        except KeyError as exc:
            raise NotFoundError(f"unknown user: {user_id}") from exc
