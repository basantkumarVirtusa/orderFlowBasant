# Skill: Inventory Atomicity Enforcer
Guarantee inventory never drops below 0 across all code paths (`AC-05`, `NFR-08`).
- Deduct stock atomically on `CONFIRMED` using optimistic/pessimistic locking or atomic SQL update (`WHERE stock >= qty`).
- Restore stock atomically on cancellation before `PACKED`.
- Log every adjustment as an append-only inventory ledger entry (`NFR-02`).
