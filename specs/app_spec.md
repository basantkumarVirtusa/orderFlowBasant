# orderflowBasant — Application Specification (BC-AINE-016)

## 1. Overview
`orderflowBasant` is a single-process, full-stack e-commerce order fulfillment platform covering order intake (stubbed upstream), warehouse routing, atomic inventory management, pick-pack-ship execution, pre-pack cancellation, delivery tracking, return initiation, and admin reporting.

## 2. Feature Specifications
- `specs/order-intake_spec.md` — `AC-01`, `AC-02`
- `specs/routing_spec.md` — `AC-03`
- `specs/inventory_spec.md` — `AC-05`
- `specs/pick-pack-ship_spec.md` — `AC-04`, `AC-06`, `AC-07`
- `specs/cancellation-refund_spec.md` — `AC-08`
- `specs/timeline_spec.md` — `AC-09`
- `specs/admin-metrics_spec.md` — `AC-10`

## 3. Cross-Cutting Non-Functional Requirements
- **NFR-01:** Fixed-point arithmetic (`BigDecimal` / `Decimal`) for all monetary values (never `float`/`double`).
- **NFR-02:** Append-only records for state transitions, inventory adjustments, shipping labels, and cancellation events.
- **NFR-03:** Zero plaintext customer PII (address, phone, email) in logs.
- **NFR-04:** Controller-layer auth separating `customer`, `warehouse_worker`, and `admin`; workers scoped to assigned warehouse.
- **NFR-05:** Append-only database migrations.
- **NFR-06:** Structured JSON logs with correlation ID and `order_id`.
- **NFR-07:** Health endpoint returns HTTP `200` within 1 second of startup.
- **NFR-08:** Structural architecture tests block shipped-order mutations, negative inventory, and cross-warehouse worker actions.
