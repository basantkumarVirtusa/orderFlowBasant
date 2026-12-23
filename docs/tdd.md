# Test-Driven Development Worked Example (AC-05)

This example shows one red-green-refactor cycle on the AC-05 requirement that cancelling an order before PACKED restores its reserved stock. It uses the real test and code from this repository.

## Red: write the failing test first

The test confirms an order through the validation gate, which reserves stock as part of the CONFIRMED transition, then releases the order and checks the on-hand level and the ledger. Releasing twice must restore stock only once.

```python
def test_ac05_release_restores_reserved_stock_once(container, ship_to_east):
    before = container.inventory.on_hand("WH-EAST", "SKU-1001")
    order = _confirmed(container, ship_to_east, sku="SKU-1001", quantity=3)

    container.inventory.release(order.order_id)
    container.inventory.release(order.order_id)

    assert container.inventory.on_hand("WH-EAST", "SKU-1001") == before
    ledger = [e for e in container.inventory_ledger.entries() if e.order_id == order.order_id]
    assert [e.delta for e in ledger] == [-3, 3]
    assert [e.reason_code for e in ledger] == ["ORDER_RESERVATION", "ORDER_RESTORE"]
```

Running the test against the repository before the change fails for the expected reason, because no release operation exists yet:

```
E       AttributeError: 'InventoryRepository' object has no attribute 'release'
```

## Green: the minimal change

The smallest change that passes the test adds a `release` method and a restore reason code. It rebuilds the net units held for the order from the append-only ledger and writes positive restore rows.

```python
ORDER_RESTORE = "ORDER_RESTORE"

    def release(self, order_id: str) -> None:
        with self._lock:
            net: dict[tuple[str, str], int] = defaultdict(int)
            for entry in self._ledger.entries():
                if entry.order_id == order_id:
                    net[(entry.warehouse_id, entry.sku)] += entry.delta
            for (warehouse_id, sku), delta in net.items():
                if delta < 0:
                    self._on_hand[(warehouse_id, sku)] += -delta
                    self._ledger.append(
                        InventoryEntry(order_id, warehouse_id, sku, -delta, ORDER_RESTORE)
                    )
```

The second call to `release` sees a net of zero for each line, so it appends nothing. That property makes restore idempotent without a separate state flag. The test now passes.

## Refactor: name the derived quantity

The ledger scan is a reusable query, not just part of the release step. The refactor extracts it into `held_by_order`, which reports units still reserved per warehouse and SKU. `release` reads that result and writes the restore rows. Behaviour is unchanged, and the test suite stays green.

```python
    def held_by_order(self, order_id: str) -> dict[tuple[str, str], int]:
        """Units still reserved for an order, per (warehouse_id, sku), derived from the ledger."""
        net: dict[tuple[str, str], int] = defaultdict(int)
        for entry in self._ledger.entries():
            if entry.order_id == order_id:
                net[(entry.warehouse_id, entry.sku)] += entry.delta
        return {key: -delta for key, delta in net.items() if delta < 0}

    def release(self, order_id: str) -> None:
        with self._lock:
            for (warehouse_id, sku), units in self.held_by_order(order_id).items():
                self._on_hand[(warehouse_id, sku)] += units
                self._ledger.append(
                    InventoryEntry(order_id, warehouse_id, sku, units, ORDER_RESTORE)
                )
```

## Why the cycle stops here

The concurrency rule for AC-05 has its own test, `test_ac05_concurrent_confirm_never_over_reserves_or_goes_negative`. It runs two threads against each order and asserts that stock never goes negative and that each order is reserved at most once. The per-order lock in `OrderRepository.lock_for`, held by `PreConfirmationGate.validate` around validation, routing, reservation and the CONFIRMED transition, satisfies that test. `RoutingService.allocate` runs only inside that lock, so a second request for the same order is rejected at the state check. The architecture test `test_nfr08_ac05_inventory_on_hand_is_written_only_under_inventory_lock` keeps future writes to on-hand stock under the inventory lock.
