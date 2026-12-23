"""Warehouse boundary (NFR-04): a worker may act only on orders assigned to their own warehouse."""
from domain.errors import PermissionDeniedError
from domain.models import Role, User


def authorize_warehouse_action(user: User, assigned_warehouse_id: str | None) -> None:
    if user.role is not Role.WAREHOUSE_WORKER:
        raise PermissionDeniedError("only warehouse workers may perform warehouse actions")
    if assigned_warehouse_id is None or user.warehouse_id != assigned_warehouse_id:
        raise PermissionDeniedError("worker may act only on orders assigned to their warehouse")
