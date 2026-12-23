# Routing Specification (AC-03)

Status: Approved. Source of truth for warehouse routing. Code and tests must match this document.

Related: `specs/inventory_spec.md` (AC-05), `specs/app_spec.md`.

## Rules

Routing selects one warehouse for a CREATED order during the validation gate, when the order is confirmed (AC-05). Candidate warehouses are evaluated in this order:

1. Daily capacity. A warehouse whose assignments for the current day have reached its daily capacity is excluded.
2. Stock. A warehouse must hold every requested SKU quantity. Reservation is all-or-nothing.
3. Proximity. A warehouse whose region matches the ship-to region ranks ahead of out-of-region fallbacks. Ties are broken by warehouse identifier, in ascending order.

The first candidate that passes the stock check receives the order.

## Per-order lock

Routing runs only while the order lock is held (`OrderRepository.lock_for`). The lock covers the state check, routing, reservation and the CONFIRMED transition as one step. A routing request for an order that is not CREATED, or that has already been routed, is rejected with InvalidOrderStateException.

## Assignment logging

Every routing decision is appended to the routing log as an append-only entry containing order_id, warehouse_id, reason code and assignment date. When no warehouse is eligible, the entry has no warehouse and the reason code NO_ELIGIBLE_WAREHOUSE is recorded.

## Reason codes

PROXIMITY_STOCK_MATCH: assigned to a warehouse in the ship-to region.
STOCK_FALLBACK_OUT_OF_REGION: assigned to a warehouse outside the ship-to region because no in-region warehouse could fulfil the order.
NO_ELIGIBLE_WAREHOUSE: no warehouse passed the capacity and stock rules. The order moves to ON_HOLD (see `specs/inventory_spec.md`, AC-05.3).

## Acceptance criteria

AC-03.1 Same-region assignment.
Given a CREATED order whose ship-to region matches a warehouse that holds all requested stock,
When the gate confirms the order,
Then the order is assigned to that warehouse with reason PROXIMITY_STOCK_MATCH.

AC-03.2 Out-of-region fallback.
Given a CREATED order whose ship-to region has no warehouse with the required stock, and another warehouse does,
When the gate confirms the order,
Then the order is assigned to the other warehouse with reason STOCK_FALLBACK_OUT_OF_REGION.

AC-03.3 Daily capacity.
Given a warehouse whose assignments for the current day equal its daily capacity,
When another order is routed on the same day,
Then that warehouse is excluded and the next eligible warehouse is used.

AC-03.4 No eligible warehouse.
Given an order that no warehouse can fulfil within capacity and stock limits,
When the gate runs,
Then the order moves to ON_HOLD, the routing log records NO_ELIGIBLE_WAREHOUSE, and no stock is reserved.

AC-03.5 Stock is all-or-nothing.
Given a warehouse that holds part of the requested quantity,
When the order is considered for that warehouse,
Then no quantity is reserved there and the next candidate is evaluated.

AC-03.6 One routing per order.
Given an order that has already been routed,
When routing is requested again,
Then InvalidOrderStateException is raised and no second reservation or routing entry is written.

AC-03.7 Concurrent requests are serialised.
Given two concurrent routing requests for the same order,
When the first request holds the per-order lock,
Then the second is rejected and exactly one reservation exists. Evidence: `docs/fix-loops/routing-double-reserve.md`.

AC-03.8 Assignment is logged.
Given any routing decision, including NO_ELIGIBLE_WAREHOUSE,
When the decision is made,
Then one append-only routing log entry is written with the order_id, warehouse_id (or none), reason code and assignment date.

## Traceability

Code: `src/services/routing.py`, `src/services/validation_gate.py`.
Tests: `tests/unit/test_routing.py`, `tests/integration/test_order_pipeline.py`.
