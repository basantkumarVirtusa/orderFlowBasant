# Fix Loop: routing double-reserve

Status: fixed in Sprint 2. Evidence recorded below.

## Finding

Two concurrent route requests for one order could each reserve stock. Routing ran as a separate call after confirmation and took no per-order lock, so two threads could both pass the state check and both reserve.

Separately, the reservation happened after the CONFIRMED transition instead of at it, which did not meet AC-05.

## Fix

1. Reservation moved to the CREATED to CONFIRMED transition. `PreConfirmationGate.validate` now runs under the per-order lock (`OrderRepository.lock_for`), performs validation, calls `RoutingService.allocate`, and then transitions the order. Stock is deducted only if the order confirms. If no warehouse can cover the order, it moves to ON_HOLD and nothing is reserved.
2. The per-order lock is kept. A second request for the same order hits the state check in the gate and is rejected with `InvalidOrderStateException`.

## Red evidence

Reproduction script (`repro_double_reserve.py`, kept outside the repo) run against the new code with the per-order lock disabled (`lock_for` replaced by a no-op), two threads, and a 50 ms delay in reserve to widen the race window. This shows the lock is what prevents the double reservation in the new flow. The outcome was:

```
mode=nolock outcomes=['ok', 'rejected'] reservation_entries=2 east_before=10 east_after=6
```

Two reservation rows exist for one order, and stock was deducted twice (10 to 6, where 8 is correct).

## Green evidence

The same script with the lock enabled:

```
mode=lock outcomes=['ok', 'rejected'] reservation_entries=1 east_before=10 east_after=8
```

One reservation row exists, and stock is deducted once (10 to 8).

## Regression test

`tests/unit/test_routing.py::test_ac03_second_concurrent_route_request_is_rejected_by_order_lock` uses the same scenario. It asserts that exactly one request is routed, the other is rejected, one reservation row exists, and on-hand stock is decremented once.

## Behaviour change

AC-03 routing no longer runs as a separate call. Callers now read the routing result from `ValidationResult` (`warehouse_id`, `routing_reason`). Orders with no eligible warehouse move to ON_HOLD, not left in CONFIRMED.
