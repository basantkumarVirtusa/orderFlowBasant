# Sprint 3 Evaluator Review

- **Contract:** `sprint-contracts/sprint-3.md`
- **Branch:** `feat/sprint-3`
- **Scope:** AC-08, AC-09, AC-10; NFR-01, NFR-02, NFR-03, NFR-04, NFR-06, NFR-08

## Results

| Check | Result |
|---|---|
| `pytest` (unit, integration, architecture) | 145 passed (baseline 85) |
| Coverage gate (`--cov-fail-under=85`) | 92.48% |
| `compileall -q src tests` | Clean |
| `.claude/hooks/inventory-non-negative-check.sh` | OK, exit 0 |
| `.claude/hooks/pii-redaction-check.sh` | OK, exit 0 |
| `node --check src/web/app.js` | OK |
| Playwright MCP UI checks | Not run in this session. Browser checks are a follow-up. HTTP and unit tests cover the UI's API contract. |

## Acceptance criteria coverage

- AC-08 (cancellation and stubbed refund): `tests/unit/test_ac08_cancellation.py`, `tests/integration/test_orders_http.py` (`test_ac08_*`). Architecture `test_nfr04_ac08_*`, `test_nfr08_ac08_*`, `test_nfr01_ac08_ac10_*`. Spec: `specs/cancellation-refund_spec.md`.
- AC-09 (order-status timeline): `tests/unit/test_ac09_timeline.py`, `tests/integration/test_orders_http.py` (`test_ac09_*`). Architecture `test_nfr04_ac09_*`. Spec: `specs/timeline_spec.md`.
- AC-10 (admin metrics): `tests/unit/test_ac10_admin_metrics.py`, `tests/integration/test_orders_http.py` (`test_ac10_*`). Architecture `test_nfr04_ac10_*`. Spec: `specs/admin-metrics_spec.md`.

## Open items for the owner

1. The refund is a stub that refunds the full order total. Payment capture is out of scope.
2. Identity uses the `X-User-Id` header against seeded users. This is a local demo scope only, and the server binds to 127.0.0.1.
3. The SLA window of 24 hours is approved (`src/domain/sla_policy.py`, `specs/admin-metrics_spec.md`).
4. The specs for AC-08, AC-09, and AC-10 are Approved.
