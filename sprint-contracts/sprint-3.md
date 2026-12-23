# Sprint 3 Contract: Cancellation, Timeline, Admin Metrics & UI

- **Branch:** `feat/sprint-3`
- **Target ACs:** AC-08, AC-09, AC-10
- **Target NFRs:** NFR-01 (Decimal money), NFR-02 (append-only events), NFR-03 (PII redaction), NFR-04 (role/warehouse boundary), NFR-06 (structured JSON logs), NFR-08 (architecture tests)
- **Rules:** No-Hand-Coding Rule · Spec-Is-Truth Rule · PR-Only Merge Rule (`--no-ff` merge to `main`)

## Scope & Acceptance Criteria

### AC-08: Cancellation & Stubbed Refund
- Customer can cancel an order strictly before it reaches `PACKED` (`CREATED`, `CONFIRMED`, `PICKED`, `ON_HOLD`).
- Attempting to cancel an order in `PACKED`, `SHIPPED`, `OUT_FOR_DELIVERY`, `DELIVERED`, or `RETURN_INITIATED` raises `InvalidOrderStateException`.
- On valid cancellation:
  - Restore deducted inventory atomically (if reserved/deducted).
  - Trigger stubbed refund using fixed-point `Decimal` (`NFR-01`, never `float`).
  - Record cancellation and refund events immutably (`NFR-02`).

### AC-09: Order-Status Timeline
- Expose an endpoint/service returning the chronological order timeline for a customer's order:
  - All state transitions with UTC timestamps.
  - Assigned warehouse details (ID/name, no internal worker PII).
  - `tracking_id` once `PACKED`.
- Enforce customer ownership / role check (`NFR-04`).

### AC-10: Admin Console & Operations Metrics
- Expose an admin-only metrics endpoint/service computing:
  - Warehouse capacity utilisation (assigned vs daily limit).
  - SLA breach count (orders exceeding target processing window).
  - Daily order volume grouped by status.
  - Pick-pack throughput.
- Enforce `admin` role boundary (`NFR-04`).

### UI & Documentation Deliverables
- Lightweight responsive web UI (`src/web/` or static HTML/CSS/JS served by the app) covering Order Status Timeline (AC-09), Cancellation button (AC-08), and Admin Metrics Dashboard (AC-10).
- `specs/cancellation-refund_spec.md`, `specs/timeline_spec.md`, and `specs/admin-metrics_spec.md` with Given-When-Then criteria.
- `docs/business-case.md` and `docs/architecture.md` (with a Mermaid diagram).
- AC-tagged unit tests for AC-08, AC-09, AC-10 and architecture tests maintaining NFR-01/NFR-08.
- Playwright verification / snapshot artifacts if Playwright is runnable in this environment.
