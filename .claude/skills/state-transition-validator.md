# Skill: State Transition Validator
Enforce valid OrderFlow lifecycle transitions:
CREATED -> CONFIRMED -> PICKED -> PACKED -> SHIPPED -> OUT_FOR_DELIVERY -> DELIVERED / RETURN_INITIATED
(Plus CREATED -> ON_HOLD on validation failure, and pre-PACKED -> CANCELLED.)
- Reject any invalid transition by raising `InvalidOrderStateException`.
- Reject any mutation of a `SHIPPED` or later order.
- Record every valid transition in an append-only history table (`NFR-02`).
