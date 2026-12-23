# Pick, Pack and Ship Specification (AC-04, AC-06, AC-07)

Status: Approved. Source of truth for order lifecycle, pick, pack and shipping behaviour. Shipping rates in section AC-07 are placeholders and are not approved business rates.

Related: `specs/inventory_spec.md` (AC-05), `specs/app_spec.md` (NFR-01 to NFR-08).

## AC-04: Order lifecycle state machine

The lifecycle is:

CREATED to CONFIRMED to PICKED to PACKED to SHIPPED to OUT_FOR_DELIVERY to DELIVERED to RETURN_INITIATED.

Other allowed edges: CREATED to ON_HOLD (validation failure), ON_HOLD to CONFIRMED (corrected order), and cancellation to CANCELLED from CREATED, ON_HOLD, CONFIRMED or PICKED only.

AC-04.1 Valid forward transitions.
Given an order in state S, where S to T is listed above,
When the transition is applied,
Then the order is in state T and a history row is appended with the previous and new state.

AC-04.2 Invalid transitions are refused.
Given an order in any state,
When a transition not listed above is requested (for example CREATED to PACKED),
Then InvalidOrderStateException is raised, the state is unchanged, and no history row is written.

AC-04.3 Cancellation boundary.
Given an order in CREATED, ON_HOLD, CONFIRMED or PICKED,
When cancellation is requested,
Then the order moves to CANCELLED.
Given an order in PACKED or any later state,
When cancellation is requested,
Then InvalidOrderStateException is raised.

AC-04.4 Shipped orders cannot be mutated.
Given an order in SHIPPED, OUT_FOR_DELIVERY, DELIVERED or RETURN_INITIATED,
When any change other than its listed lifecycle edge is requested,
Then InvalidOrderStateException is raised with the message "cannot be mutated", and the order is unchanged.
The listed edges are SHIPPED to OUT_FOR_DELIVERY, OUT_FOR_DELIVERY to DELIVERED, and DELIVERED to RETURN_INITIATED.

## AC-06: Warehouse pick

AC-06.1 Assigned worker completes a pick.
Given a CONFIRMED order routed to warehouse W, and a warehouse worker assigned to W,
When the worker submits collected items that exactly cover every order line,
Then the order moves to PICKED.

AC-06.2 Partial pick.
Given a CONFIRMED order,
When the collected items do not cover every order line,
Then PartialPickException is raised, the order stays CONFIRMED, and no history row is written.

AC-06.3 Over-pick and foreign SKUs.
Given a CONFIRMED order,
When collected quantities exceed ordered quantities, or include a SKU not on the order,
Then InvalidRequestError is raised and the order stays CONFIRMED.

AC-06.4 Warehouse boundary (NFR-04).
Given a CONFIRMED order routed to warehouse W,
When a warehouse worker assigned to a different warehouse attempts the pick,
Then PermissionDeniedError is raised and the order stays CONFIRMED.

AC-06.5 Role boundary (NFR-04).
Given a CONFIRMED order,
When a customer or admin attempts the pick,
Then PermissionDeniedError is raised and the order stays CONFIRMED.

AC-06.6 State requirement.
Given an order not in CONFIRMED state,
When a pick is attempted,
Then InvalidOrderStateException is raised.

## AC-07: Pack and stubbed shipping label

AC-07.1 Label generation on pack.
Given a PICKED order routed to warehouse W, and a worker assigned to W,
When the worker packs the order,
Then the order moves to PACKED, one shipping label row is appended with zone, total weight, shipping cost and tracking_id, and a history row is written with reason SHIPPING_LABEL_GENERATED.

AC-07.2 Shipping cost.
Shipping cost is a Decimal, never a float. Cost equals the zone base fee plus the weight surcharge for the total shipment weight (section below). Total weight is the sum over order lines of the SKU weight multiplied by the ordered quantity.

AC-07.3 Immutable tracking identifier.
Given a PACKED order,
When pack is requested again,
Then InvalidOrderStateException is raised, and the stored label is unchanged. Label rows are frozen and are never rewritten.

AC-07.4 Warehouse and role gating on pack (NFR-04).
Given a PICKED order routed to warehouse W,
When a worker assigned to a different warehouse, or a user with the customer or admin role, attempts to pack,
Then PermissionDeniedError is raised and the order stays PICKED.

AC-07.5 State requirement.
Given an order not in PICKED state,
When pack is attempted,
Then InvalidOrderStateException is raised.

AC-07.6 Structured log without PII (NFR-03, NFR-06).
When an order is packed, a structured JSON log event `order_packed` is emitted with order_id and correlation_id. Ship-to fields and customer contact details are never logged.

### Shipping rate table (PLACEHOLDER)

These values are synthetic. They are defined in `src/domain/shipping_policy.py` and must be replaced by approved business rates before any production use. Any change requires a spec update and owner approval.

Zone assignment by ship-to region:

| Region | Zone |
|---|---|
| EAST | ZONE-A |
| WEST | ZONE-B |
| any other or missing | ZONE-C (default) |

Zone base fee (USD, fixed-point Decimal):

| Zone | Base fee |
|---|---|
| ZONE-A | 4.00 |
| ZONE-B | 6.00 |
| ZONE-C | 9.00 |

Weight surcharge (tier upper bound is inclusive, total shipment weight in grams):

| Total weight | Surcharge |
|---|---|
| up to 1000 g | 0.00 |
| 1001 g to 5000 g | 2.50 |
| above 5000 g | 6.00 |

SKU weights (placeholder, grams): SKU-1001 is 800 g, SKU-2002 is 250 g.

Worked example: two units of SKU-1001 weigh 1600 g. The region is EAST, so the zone is ZONE-A. Cost is 4.00 plus 2.50, which is 6.50.

## Traceability

Code: `src/domain/state_machine.py`, `src/services/pick_service.py`, `src/domain/pick_policy.py`, `src/services/pack_service.py`, `src/domain/shipping_policy.py`, `src/domain/access_policy.py`, `src/services/cancellation.py`.
Tests: `tests/unit/test_ac04_state_machine.py`, `tests/unit/test_ac06_pick.py`, `tests/unit/test_ac07_pack.py`, `tests/architecture/test_nfr_guards.py`.
