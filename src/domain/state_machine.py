"""Sole writer of Order.state. Enforces the OrderFlow lifecycle (state-transition-validator skill).

AC-04: the lifecycle edges are listed explicitly. Cancellation is allowed from any state before PACKED.
Shipped-or-later orders accept only their listed lifecycle edges; every other change is refused.
"""
from domain.errors import InvalidOrderStateException
from domain.models import Order, OrderState

S = OrderState

SHIPPED_OR_LATER = frozenset({S.SHIPPED, S.OUT_FOR_DELIVERY, S.DELIVERED, S.RETURN_INITIATED})

# AC-08: cancellation is allowed strictly before PACKED.
CANCELLABLE_STATES = frozenset({S.CREATED, S.ON_HOLD, S.CONFIRMED, S.PICKED})

ALLOWED_TRANSITIONS = {
    S.CREATED: frozenset({S.CONFIRMED, S.ON_HOLD, S.CANCELLED}),
    S.ON_HOLD: frozenset({S.CONFIRMED, S.CANCELLED}),
    S.CONFIRMED: frozenset({S.PICKED, S.CANCELLED}),
    S.PICKED: frozenset({S.PACKED, S.CANCELLED}),
    S.PACKED: frozenset({S.SHIPPED}),
    S.SHIPPED: frozenset({S.OUT_FOR_DELIVERY}),
    S.OUT_FOR_DELIVERY: frozenset({S.DELIVERED}),
    S.DELIVERED: frozenset({S.RETURN_INITIATED}),
}


def can_transition(current: OrderState, to_state: OrderState) -> bool:
    """Pure check with no mutation, so a service can validate before doing side effects."""
    return to_state in ALLOWED_TRANSITIONS.get(current, frozenset())


def transition(order: Order, to_state: OrderState) -> tuple[OrderState, OrderState]:
    current = order.state
    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    if to_state not in allowed:
        if current in SHIPPED_OR_LATER:
            raise InvalidOrderStateException(f"order in state {current.value} cannot be mutated")
        raise InvalidOrderStateException(
            f"invalid transition {current.value} -> {to_state.value}"
        )
    order.state = to_state
    return current, to_state
