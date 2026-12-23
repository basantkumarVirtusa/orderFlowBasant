"""AC-06: a pick is complete only when collected quantities cover every order line exactly."""
from collections import Counter
from typing import Iterable

from domain.errors import InvalidRequestError, PartialPickException
from domain.models import OrderLine


def verify_complete_pick(lines: Iterable[OrderLine], collected: Iterable[tuple[str, int]]) -> None:
    required: Counter[str] = Counter()
    for line in lines:
        required[line.sku] += line.quantity

    picked: Counter[str] = Counter()
    for sku, quantity in collected:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise InvalidRequestError("collected quantity must be a positive integer")
        picked[sku] += quantity

    if set(picked) - set(required):
        raise InvalidRequestError("collected items include SKUs not on the order")
    if any(picked[sku] > required[sku] for sku in picked):
        raise InvalidRequestError("collected quantity exceeds ordered quantity")
    if any(picked[sku] < quantity for sku, quantity in required.items()):
        raise PartialPickException("collected items do not cover the order; order remains CONFIRMED")
