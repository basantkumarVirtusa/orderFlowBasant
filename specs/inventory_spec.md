# Inventory Specification (AC-05)

Status: Approved. Source of truth for inventory behaviour. Code and tests must match this document.

Related: `specs/pick-pack-ship_spec.md` (AC-04, AC-06, AC-07), `specs/app_spec.md` (NFR-02, NFR-08).

## Rules

Stock is deducted when an order transitions from CREATED to CONFIRMED, never earlier. Routing (AC-03) selects the warehouse as part of that transition, so the reservation and the transition happen under the same per-order lock. Every adjustment is an append-only ledger row (NFR-02). On-hand quantity must never fall below zero under any code path or concurrent update.

## Acceptance criteria

AC-05.1 Deduct on confirmation.
Given an order in CREATED state that passes the validation gate, and a warehouse that holds every requested SKU quantity,
When the gate transitions the order to CONFIRMED,
Then on-hand stock at the routed warehouse decreases by the ordered quantity, and one ledger row with reason ORDER_RESERVATION and a negative delta is appended.

AC-05.2 No deduction before confirmation.
Given an order in CREATED state that fails validation (unknown SKU or incomplete address),
When the gate runs,
Then the order moves to ON_HOLD, and no ledger row or stock change exists for the order.

AC-05.3 No eligible warehouse holds the order.
Given an order that passes validation but no warehouse can cover every line within daily capacity,
When the gate runs,
Then the order moves to ON_HOLD with failure code NO_ELIGIBLE_WAREHOUSE, the routing log records a NO_ELIGIBLE_WAREHOUSE reason code, and no stock is reserved.

AC-05.4 Reservation is all-or-nothing and never negative.
Given a warehouse with insufficient stock for any one line of an order,
When that warehouse is considered,
Then no line is reserved at that warehouse and on-hand stock is unchanged.

AC-05.5 Concurrent confirmation never over-reserves.
Given N orders competing for limited stock and two threads per order requesting confirmation at the same time,
When all requests complete,
Then each order has at most one reservation, on-hand stock is never negative, and the number of confirmed orders equals the number of reservations.

AC-05.6 Second concurrent request is rejected.
Given two concurrent confirmation requests for the same order,
When the first request holds the per-order lock,
Then the second request is rejected with InvalidOrderStateException, and exactly one reservation exists. Evidence: `docs/fix-loops/routing-double-reserve.md`.

AC-05.7 Restore on cancellation before PACKED.
Given a CONFIRMED or PICKED order holding reserved stock,
When the order is cancelled,
Then each reserved line is restored once, with a ledger row with reason ORDER_RESTORE and a positive delta. A repeated release restores nothing further.

AC-05.8 No restore after PACKED.
Given a PACKED order,
When cancellation is requested,
Then InvalidOrderStateException is raised, and on-hand stock is not restored.

AC-05.9 Append-only ledger.
Given any inventory adjustment,
When it is recorded,
Then a new ledger row is appended. Existing rows are never updated or deleted.

## Traceability

Code: `src/repositories/inventory_repository.py`, `src/services/validation_gate.py`, `src/services/routing.py`, `src/services/cancellation.py`.
Tests: `tests/unit/test_ac05_inventory.py`, `tests/unit/test_routing.py`, `tests/architecture/test_nfr_guards.py`.
