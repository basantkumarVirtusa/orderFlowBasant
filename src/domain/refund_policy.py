"""AC-08.4: stubbed refund amount. Fixed-point Decimal only (NFR-01).

Payment capture and gateway calls are out of scope for Sprint 3. The stub refunds the full order
total on every valid cancellation. Replace it with the payment integration later.
"""
from decimal import Decimal

from domain.models import Order
from domain.money import to_money

REFUND_CURRENCY = "USD"


def stub_refund_amount(order: Order) -> Decimal:
    return to_money(order.total)
