# Cancellation and Stubbed Refund Specification (AC-08)

Status: Approved. Source of truth for cancellation and refund behaviour.

Related: `specs/pick-pack-ship_spec.md` (AC-04 lifecycle), `specs/inventory_spec.md` (AC-05.7 restore), `specs/app_spec.md` (NFR-01, NFR-02, NFR-04, NFR-06).

## AC-08: Cancellation and stubbed refund

AC-08.1 Cancel before PACKED.
Given an order in CREATED, ON_HOLD, CONFIRMED or PICKED,
When the owning customer or an admin requests cancellation,
Then the order moves to CANCELLED, a history row is appended with reason ORDER_CANCELLED, and the order is returned as CANCELLED.

AC-08.2 Refused at PACKED and later.
Given an order in PACKED, SHIPPED, OUT_FOR_DELIVERY, DELIVERED or RETURN_INITIATED,
When cancellation is requested,
Then InvalidOrderStateException is raised, the order state is unchanged, and no history, inventory, or refund row is written.

AC-08.3 Atomic inventory restore.
Given a cancellation of an order that holds reserved stock,
When the cancellation succeeds,
Then every reserved (warehouse, SKU) quantity is restored in the same operation as the state change, and the on-hand level never goes negative.
Given an order that holds no reservation (CREATED or ON_HOLD),
When the cancellation succeeds,
Then no inventory row is written.

AC-08.4 Stubbed refund in Decimal.
Given a successful cancellation,
When the refund is issued,
Then exactly one refund record is appended with an amount equal to the order total, computed as `decimal.Decimal` quantized to two places (ROUND_HALF_UP), never `float` (NFR-01).
The refund is a stub. Payment capture and gateway calls are out of scope for Sprint 3.

AC-08.5 Immutable cancellation and refund events.
Given a successful cancellation,
Then the history row and the refund row are append-only (NFR-02). Neither log exposes update or delete, and the refund record is a frozen value.

AC-08.6 Ownership and role boundary (NFR-04).
Given a cancellation request,
When the actor is a customer who does not own the order, or a warehouse worker,
Then PermissionDeniedError is raised and the order is unchanged.

AC-08.7 Structured log without PII (NFR-03, NFR-06).
When a cancellation succeeds, the structured JSON event `order_cancelled` and the event `order_refund_issued` are emitted with order_id, correlation_id, and the refund amount as a string. Ship-to fields and contact details are never logged.

## HTTP contract

- `POST /orders/{order_id}/cancel` with header `X-User-Id`.
- `200` with `{"order_id", "state": "CANCELLED", "refund": {"amount": "<decimal string>", "currency": "USD"}}`.
- `401` when the header is missing or names an unknown user.
- `403` for PermissionDeniedError. `404` for an unknown order. `409` for InvalidOrderStateException.

## Traceability

Code: `src/services/cancellation.py`, `src/domain/refund_policy.py`, `src/domain/state_machine.py`, `src/repositories/append_only_log.py`.
Tests: `tests/unit/test_ac08_cancellation.py`, `tests/architecture/test_nfr_guards.py`.
