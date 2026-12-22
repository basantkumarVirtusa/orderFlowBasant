# Agent: archtest-author-agent
Maintains structural architecture tests under `tests/architecture/` (`NFR-08`).
- Enforces layered dependencies (controllers -> services -> repositories -> domain).
- Verifies shipped orders cannot be mutated, inventory cannot drop below 0, and warehouse workers cannot access orders outside their assigned warehouse.
