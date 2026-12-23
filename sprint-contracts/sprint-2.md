# Sprint 2 Contract: Core Fulfillment, State Machine & Atomic Inventory

- **Branch:** `feat/sprint-2`
- **Target ACs:** AC-04, AC-05, AC-06, AC-07
- **Target NFRs:** NFR-01 (Decimal money), NFR-02 (append-only events), NFR-03 (PII redaction), NFR-04 (role/warehouse boundary), NFR-06 (structured JSON logs), NFR-08 (architecture tests)
- **Rules:** No-Hand-Coding Rule · Spec-Is-Truth Rule · PR-Only Merge Rule (`--no-ff` merge to `main`)

## Scope & Acceptance Criteria

### AC-04: Order Lifecycle State Machine
- Enforce valid transitions:
  `CREATED → CONFIRMED → PICKED → PACKED → SHIPPED → OUT_FOR_DELIVERY → DELIVERED`
  and `DELIVERED → RETURN_INITIATED` (plus cancellation from `< PACKED` to `CANCELLED`).
- Any invalid transition must raise `InvalidOrderStateException`.
- Shipped orders (`SHIPPED`, `OUT_FOR_DELIVERY`, `DELIVERED`, `RETURN_INITIATED`) cannot be mutated.

### AC-05: Atomic Inventory Management
- Deduct inventory atomically when an order transitions to `CONFIRMED`.
- Restore inventory when an order is cancelled before reaching `PACKED`.
- Inventory levels **must never** become negative under any code path or concurrent update.
- All inventory adjustments are append-only (`NFR-02`).

### AC-06: Warehouse Pick Workflow
- Warehouse worker marks a `CONFIRMED` order as `PICKED` with the collected items list.
- Partial picks raise `PartialPickException` and keep the order in `CONFIRMED` state.
- Role boundary (`NFR-04`): worker can only pick orders assigned to their own warehouse.

### AC-07: Pack & Stubbed Shipping Label Generation
- On transition to `PACKED`, trigger stubbed shipping label generation.
- Calculate shipping cost using **fixed-point `Decimal`** (`NFR-01`, never `float`) based on configurable zone and weight rules.
- Record `tracking_id` immutably (`NFR-02`).

## Required Deliverables & Exit Criteria
- Domain rule/policy/validator modules under `src/domain/`.
- Service/API layer updates wired cleanly behind layered boundaries (`controllers / services / repositories / domain`).
- AC-tagged unit tests covering AC-04, AC-05, AC-06, AC-07 (including concurrent confirm test for AC-05 and partial-pick test for AC-06).
- Architecture tests under `tests/architecture/` covering NFR-01 (no `float` for money/shipping cost) and NFR-08 (immutability of shipped orders, non-negative inventory).
- `docs/tdd.md` updated with a red–green–refactor worked example for AC-05.
- `pytest` passes with coverage gate and guardrail hooks (`.claude/hooks/*.sh`) pass with LF line endings.
