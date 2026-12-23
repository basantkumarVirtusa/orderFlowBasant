# Order-Status Timeline Specification (AC-09)

Status: Approved. Source of truth for the order timeline view.

Related: `specs/pick-pack-ship_spec.md` (AC-04, AC-07), `specs/routing_spec.md` (AC-03), `specs/app_spec.md` (NFR-03, NFR-04).

## AC-09: Order-status timeline

AC-09.1 Chronological transitions with UTC timestamps.
Given an order with history rows,
When its timeline is requested,
Then every state transition is returned in the order it was recorded, each with `from_state`, `to_state`, `reason_code`, and `occurred_at` as an ISO 8601 UTC string ending in `Z`, and timestamps never decrease from one event to the next.

AC-09.2 Assigned warehouse.
Given an order routed to warehouse W,
When its timeline is requested,
Then the response includes `warehouse` with `warehouse_id` and `name` of W.
Given an order with no warehouse (CREATED, or ON_HOLD with no eligible warehouse),
Then `warehouse` is `null`.
The response never includes worker identifiers, worker names, or any other internal worker PII.

AC-09.3 Tracking identifier once PACKED.
Given an order that has not been packed,
Then `tracking_id` is `null`.
Given an order in PACKED or any later state,
Then `tracking_id` equals the identifier of its shipping label.

AC-09.4 Ownership and role boundary (NFR-04).
Given an order,
When the actor is the customer who owns it, an admin, or a warehouse worker assigned to the order's warehouse,
Then the timeline is returned.
When the actor is any other customer, or a warehouse worker assigned to a different warehouse,
Then PermissionDeniedError is raised and no timeline data is returned.

AC-09.5 PII redaction (NFR-03).
The timeline response never includes `ship_to`, names, addresses, phone numbers, or email addresses, and no ship-to value is written to logs.

## HTTP contract

- `GET /orders/{order_id}/timeline` with header `X-User-Id`.
- `200` with `{"order_id", "current_state", "warehouse", "tracking_id", "events": [...]}`.
- `401` when the header is missing or names an unknown user. `403` for PermissionDeniedError. `404` for an unknown order.

## Traceability

Code: `src/services/timeline.py`, `src/domain/access_policy.py`, `src/repositories/append_only_log.py`, `src/repositories/order_repository.py`.
Tests: `tests/unit/test_ac09_timeline.py`, `tests/architecture/test_nfr_guards.py`.
