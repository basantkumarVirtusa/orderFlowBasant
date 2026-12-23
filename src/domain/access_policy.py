"""Access boundaries (NFR-04).

Warehouse actions are limited to workers of the assigned warehouse. Customer-facing views are limited
to the owning customer. Admin-only reads require the admin role. Each check raises
PermissionDeniedError and never returns partial data.
"""
from domain.errors import PermissionDeniedError
from domain.models import Role, User


def authorize_warehouse_action(user: User, assigned_warehouse_id: str | None) -> None:
    if user.role is not Role.WAREHOUSE_WORKER:
        raise PermissionDeniedError("only warehouse workers may perform warehouse actions")
    if assigned_warehouse_id is None or user.warehouse_id != assigned_warehouse_id:
        raise PermissionDeniedError("worker may act only on orders assigned to their warehouse")


def authorize_customer(user: User) -> None:
    if user.role is not Role.CUSTOMER:
        raise PermissionDeniedError("only customers may submit orders")


def authorize_cancellation(user: User, customer_id: str) -> None:
    """AC-08.6: the owning customer or an admin may cancel. Workers may not."""
    if user.role is Role.ADMIN:
        return
    if user.role is Role.CUSTOMER and user.user_id == customer_id:
        return
    raise PermissionDeniedError("only the owning customer or an admin may cancel this order")


def authorize_order_view(user: User, customer_id: str, assigned_warehouse_id: str | None) -> None:
    """AC-09.4: owning customer, admin, or worker of the assigned warehouse may view a timeline."""
    if user.role is Role.ADMIN:
        return
    if user.role is Role.CUSTOMER and user.user_id == customer_id:
        return
    if (
        user.role is Role.WAREHOUSE_WORKER
        and assigned_warehouse_id is not None
        and user.warehouse_id == assigned_warehouse_id
    ):
        return
    raise PermissionDeniedError("order is not visible to this user")


def authorize_admin(user: User) -> None:
    """AC-10.1: admin role only."""
    if user.role is not Role.ADMIN:
        raise PermissionDeniedError("admin role required")
