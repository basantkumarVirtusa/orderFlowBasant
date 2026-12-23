# Admin Console and Operations Metrics Specification (AC-10)

Status: Approved. Source of truth for the admin console and operations metrics.

Related: `specs/routing_spec.md` (AC-03 daily capacity), `specs/pick-pack-ship_spec.md` (AC-06, AC-07), `specs/app_spec.md` (NFR-04, NFR-06).

## AC-10: Admin console and operations metrics

AC-10.1 Admin-only access (NFR-04).
Given a metrics request,
When the actor has the `admin` role,
Then the metrics are returned.
When the actor is a customer or a warehouse worker,
Then PermissionDeniedError is raised and no metrics are returned.

AC-10.2 Warehouse capacity utilisation.
Given the current UTC day,
Then for each warehouse the response includes `warehouse_id`, `name`, `assigned_today` (assignments recorded for today), `daily_capacity`, and `utilisation_pct` = assigned_today / daily_capacity x 100, computed as `Decimal` and quantized to two places (ROUND_HALF_UP).

AC-10.3 SLA breach count.
The SLA window is 24 hours (`SLA_WINDOW_HOURS = 24`).
An order is an SLA breach when its processing time exceeds the window. Processing time runs from its CREATED timestamp to its PACKED timestamp, or to the metrics `as_of` time if it is not yet PACKED.
Orders in CANCELLED are excluded from the count.
The response includes `sla_window_hours` and `sla_breaches` (an integer).

AC-10.4 Daily order volume by status.
The response includes `daily_volume`, keyed by UTC date (`YYYY-MM-DD`). Each value maps the current status of the orders created that day to their counts.

AC-10.5 Pick-pack throughput.
For the current UTC day, the response includes `pick_pack_throughput`, keyed by warehouse ID, with `picked` and `packed` counts of PICKED and PACKED transitions recorded today.

AC-10.6 Read-only and no PII.
The metrics response contains aggregate counts only. It never includes order lines, ship-to data, customer IDs, or worker identifiers.

## HTTP contract

- `GET /admin/metrics` with header `X-User-Id`.
- `200` with `{"as_of", "sla_window_hours", "sla_breaches", "warehouses": [...], "daily_volume": {...}, "pick_pack_throughput": {...}}`.
- `401` when the header is missing or names an unknown user. `403` for PermissionDeniedError.

## Traceability

Code: `src/services/admin_metrics.py`, `src/domain/access_policy.py`, `src/domain/sla_policy.py`.
Tests: `tests/unit/test_ac10_admin_metrics.py`, `tests/architecture/test_nfr_guards.py`.
