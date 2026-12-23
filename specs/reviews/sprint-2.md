# Sprint 2 Evaluator Review

- **Contract:** `sprint-contracts/sprint-2.md`
- **Branch:** `feat/sprint-2`
- **Scope:** AC-04, AC-05, AC-06, AC-07; NFR-01, NFR-02, NFR-03, NFR-04, NFR-06, NFR-08

## Results (initial run, before alignment)

| Check | Result |
|---|---|
| `pytest` (unit, integration, architecture) | 83 passed (baseline 32) |
| Coverage gate (`--cov-fail-under=85`) | 94.03% |
| `compileall -q src tests` | Clean |
| `.claude/hooks/inventory-non-negative-check.sh` | OK, exit 0 |
| `.claude/hooks/pii-redaction-check.sh` | OK, exit 0 |
| Playwright MCP UI checks | Not applicable: the repo is a backend service with no UI |

## Results (after spec and code alignment)

Stock is now deducted at the CONFIRMED transition, the spec files exist, and the routing double-reserve fix loop has red and green evidence. Re-run results are recorded in the commit that contains this section.

| Check | Result |
|---|---|
| `pytest` (unit, integration, architecture) | 85 passed |
| Coverage gate (`--cov-fail-under=85`) | 93.77% |
| `.claude/hooks/inventory-non-negative-check.sh` | OK |
| `.claude/hooks/pii-redaction-check.sh` | OK |
| Routing double-reserve reproduction | Red without lock (2 reservations), green with lock (1 reservation). See `docs/fix-loops/routing-double-reserve.md` |

## Acceptance criteria coverage

- AC-04 (state machine): `tests/unit/test_ac04_state_machine.py`, architecture `test_nfr08_ac04_*`. Spec: `specs/pick-pack-ship_spec.md`.
- AC-05 (atomic inventory): `tests/unit/test_ac05_inventory.py` and `tests/unit/test_routing.py`, including the concurrent confirm test and the concurrent second-request test. Architecture `test_nfr08_ac05_*`. Spec: `specs/inventory_spec.md`.
- AC-06 (pick workflow): `tests/unit/test_ac06_pick.py`, including the partial-pick test. Architecture `test_nfr04_ac06_*`. Spec: `specs/pick-pack-ship_spec.md`.
- AC-07 (pack and label): `tests/unit/test_ac07_pack.py`. Architecture `test_nfr01_ac07_*`. Spec: `specs/pick-pack-ship_spec.md`.

## Open items for the owner

1. Shipping rates are placeholders. The exact values are documented in `specs/pick-pack-ship_spec.md`. Approved business rates are needed before production use.
2. The AC-03 routing rules have no spec file. `specs/routing_spec.md` is referenced by `specs/app_spec.md` but does not exist yet.
3. Pack is gated by warehouse and by role, as documented in `specs/pick-pack-ship_spec.md` (AC-07.4).
4. Both new spec files are drafts pending owner approval.
