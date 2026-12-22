"""Sole writer of Order.state. Enforces the OrderFlow lifecycle (state-transition-validator skill)."""
from domain.errors import InvalidOrderStateException
from domain.models import Order, OrderState

S = OrderState

SHIPPED_OR_LATER = frozenset({S.SHIPPED, S.OUT_FOR_DELIVERY, S.DELIVERED, S.RETURN_INITIATED})

ALLOWED_TRANSITIONS = {
    S.CREATED: frozenset({S.CONFIRMED, S.ON_HOLD}),
    S.ON_HOLD: frozenset({S.CONFIRMED, S.CANCELLED}),
    S.CONFIRMED: frozenset({S.PICKED, S.CANCELLED}),
    S.PICKED: frozenset({S.PACKED, S.CANCELLED}),
    S.PACKED: frozenset({S.SHIPPED}),
    S.SHIPPED: frozenset({S.OUT_FOR_DELIVERY}),
    S.OUT_FOR_DELIVERY: frozenset({S.DELIVERED, S.RETURN_INITIATED}),
}


def transition(order: Order, to_state: OrderState) -> tuple[OrderState, OrderState]:
    current = order.state
    if current in SHIPPED_OR_LATER:
        raise InvalidOrderStateException(f"order in state {current.value} cannot be mutated")
    if to_state not in ALLOWED_TRANSITIONS.get(current, frozenset()):
        raise InvalidOrderStateException(
            f"invalid transition {current.value} -> {to_state.value}"
        )
    order.state = to_state
    return current, to_state
