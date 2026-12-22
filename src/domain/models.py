from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from domain.money import to_money


class OrderState(Enum):
    CREATED = "CREATED"
    ON_HOLD = "ON_HOLD"
    CONFIRMED = "CONFIRMED"
    PICKED = "PICKED"
    PACKED = "PACKED"
    SHIPPED = "SHIPPED"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    RETURN_INITIATED = "RETURN_INITIATED"
    CANCELLED = "CANCELLED"


class Role(Enum):
    CUSTOMER = "customer"
    WAREHOUSE_WORKER = "warehouse_worker"
    ADMIN = "admin"


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price: Decimal

    @property
    def line_total(self) -> Decimal:
        return to_money(self.unit_price * self.quantity)


@dataclass
class Order:
    order_id: str
    customer_id: str
    lines: tuple
    ship_to: dict
    state: OrderState
    correlation_id: str

    @property
    def total(self) -> Decimal:
        return to_money(sum((line.line_total for line in self.lines), Decimal("0")))


@dataclass(frozen=True)
class Warehouse:
    warehouse_id: str
    name: str
    region: str
    daily_capacity: int


@dataclass(frozen=True)
class Sku:
    sku: str
    name: str
    reference_price: Decimal


@dataclass(frozen=True)
class User:
    user_id: str
    role: Role
    warehouse_id: str | None
