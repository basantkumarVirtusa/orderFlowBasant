# OrderFlow Business Case

## Problem

Order fulfilment spans intake, warehouse routing, picking, packing, shipping, and returns. Without a single source of truth, customers cannot see where their order is, warehouses cannot see their daily capacity, and operations cannot measure service-level performance. Cancellations also risk leaving reserved stock stranded or refunds unrecorded.

## Objective

OrderFlow gives customers, warehouse staff, and administrators one consistent view of each order. It also restores stock correctly on cancellation and gives operations measurable indicators. Sprint 3 delivers three capabilities:

- **Cancellation and refund (AC-08).** A customer may cancel any order before it is packed. Reserved stock is restored atomically, and a refund record is issued.
- **Order-status timeline (AC-09).** Customers, assigned warehouse staff, and admins see each state transition in UTC order, the assigned warehouse, and the tracking identifier once packed.
- **Admin metrics (AC-10).** Administrators see warehouse capacity utilisation, SLA breach counts, daily volume by status, and pick-pack throughput.

## Value

| Stakeholder | Benefit |
|---|---|
| Customer | Clear order status and self-service cancellation before packing |
| Warehouse worker | Visibility of assigned orders only, with no access to other warehouses |
| Administrator | Daily operations view for capacity planning and SLA follow-up |
| Finance | Decimal-exact refund and order-total records, with append-only history for audit |
| Engineering | Layered architecture with architecture tests that keep the rules in place |

## Scope

In scope: backend services and HTTP endpoints for AC-08, AC-09, and AC-10, a lightweight browser console in `src/web/`, and the associated tests and specs.

Out of scope: production authentication, payment capture and gateway integration, carrier integration for tracking identifiers, persistent storage, and the approved shipping and SLA business rules.

## Assumptions and placeholders

- The SLA window is 24 hours, as approved in `specs/admin-metrics_spec.md`.
- Shipping rates remain placeholders (`specs/pick-pack-ship_spec.md`).
- The refund is a stub for the full order total. The payment design decides the real refund rule.

## Success measures

- All AC-08, AC-09, and AC-10 acceptance criteria pass in the automated test suite.
- Architecture tests keep the no-float, role-check, and state-writer rules in place.
- Cancellation after packing is refused in every test path.
- Operations can read breach counts and utilisation from one endpoint.

## Risks

| Risk | Mitigation |
|---|---|
| Placeholder shipping values reach production | Specs state the placeholder status and require owner approval before production use. |
| Stub refund is mistaken for a real payment | The code and specs mark it as a stub, and the refund log records the stub reason code. |
| In-memory state loses data on restart | Accepted for the prototype. Persistence is a later sprint. |
| Header-based identity is trusted outside a local setting | The service binds to 127.0.0.1 only, and the spec marks the identity scheme as local demo scope. |
