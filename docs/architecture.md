# OrderFlow Architecture

OrderFlow is a single-process service with four layers: controllers, services, repositories, and domain. Dependencies point one way: controllers call services, services call repositories and domain, and repositories call domain. The architecture tests in `tests/architecture/test_layering.py` enforce this direction (NFR-08).

## Layered architecture

```mermaid
flowchart TB
    subgraph Controllers
        HTTP["controllers/http.py<br/>routing and status mapping"]
        OC["controllers/orders.py"]
        ST["controllers/static_files.py<br/>src/web UI"]
    end
    subgraph Services
        CAN["cancellation.py (AC-08)"]
        TL["timeline.py (AC-09)"]
        AM["admin_metrics.py (AC-10)"]
        ID["identity.py"]
        SUB["order_submission.py"]
        PICK["pick / pack / routing / gate"]
    end
    subgraph Repositories
        ORD["OrderRepository"]
        INV["InventoryRepository (sole on-hand writer)"]
        LOG["AppendOnlyLog: history, refunds, routing, labels, ledger"]
        REF["Warehouse / Catalog / User repositories"]
    end
    subgraph Domain
        SM["state_machine.py (sole writer of state)"]
        AP["access_policy.py (NFR-04)"]
        RP["refund_policy.py (Decimal)"]
        SLA["sla_policy.py"]
        MON["money.py (Decimal)"]
    end
    HTTP --> OC
    HTTP --> ST
    OC --> ID
    OC --> SUB
    OC --> CAN
    OC --> TL
    OC --> AM
    OC --> PICK
    CAN --> ORD
    CAN --> INV
    CAN --> LOG
    TL --> ORD
    TL --> LOG
    AM --> ORD
    AM --> LOG
    ORD --> SM
    CAN --> SM
    CAN --> RP
    TL --> AP
    AM --> AP
    CAN --> AP
    AM --> SLA
    RP --> MON
```

Controllers never import repositories. They resolve the caller through `IdentityService`, call one service, and map domain exceptions to HTTP status codes: 401 unauthenticated, 403 permission denied, 404 not found, 409 invalid state or stock conflict, 400 invalid request.

## Order lifecycle and cancellation boundary

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONFIRMED: validation passed (stock reserved)
    CREATED --> ON_HOLD: validation failed
    ON_HOLD --> CONFIRMED: corrected order
    CONFIRMED --> PICKED: worker pick
    PICKED --> PACKED: worker pack (tracking_id issued)
    PACKED --> SHIPPED
    SHIPPED --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    DELIVERED --> RETURN_INITIATED
    CREATED --> CANCELLED: AC-08
    ON_HOLD --> CANCELLED: AC-08
    CONFIRMED --> CANCELLED: AC-08 (stock restored)
    PICKED --> CANCELLED: AC-08 (stock restored)
    PACKED --> [*]: cancellation refused (InvalidOrderStateException)
```

## Cancellation sequence (AC-08)

```mermaid
sequenceDiagram
    participant UI as Browser UI
    participant C as controllers/orders
    participant S as CancellationService
    participant O as OrderRepository
    participant I as InventoryRepository
    participant L as AppendOnlyLog (history, refunds)
    UI->>C: POST /orders/{id}/cancel (X-User-Id)
    C->>S: cancel_as(actor, order_id)
    S->>O: get(order) and lock_for(order)
    S->>S: authorize_cancellation (owner or admin)
    S->>S: check CANCELLABLE_STATES and can_transition (pure)
    S->>I: release(order) restores reserved stock atomically
    S->>O: transition(order, CANCELLED)
    S->>L: append history row (ORDER_CANCELLED)
    S->>L: append refund row (Decimal, stub)
    S-->>C: CancellationResult
    C-->>UI: 200 with refund amount
```

## Component responsibilities

| Layer | Responsibility | Sprint 3 additions |
|---|---|---|
| Controllers | HTTP routing, JSON, status mapping, static UI | `orders.py`, `static_files.py`, `server.py` entry |
| Services | Use cases and orchestration under per-order locks | Cancellation with refund, timeline view, admin metrics, identity, submission |
| Repositories | State storage and append-only logs | `RefundEntry` log, `occurred_at` on history, `all()` and `get()` lookups |
| Domain | Rules, policies, and value types | Access checks, refund stub, SLA policy, `CANCELLABLE_STATES` |

## Non-functional guarantees

- **NFR-01:** Monetary values use `decimal.Decimal` in the domain, refund, and metrics code. Architecture tests reject `float`.
- **NFR-02:** History, refund, label, and inventory logs are append-only. They expose only `append` and `entries`.
- **NFR-03:** Ship-to data and contact details never reach logs or responses. The timeline and metrics responses carry no PII.
- **NFR-04:** Role and warehouse checks run before any data is read or changed.
- **NFR-06:** Each state change emits a JSON event with `order_id` and `correlation_id`.
- **NFR-08:** Architecture tests enforce layering, the no-float rule, the state-writer rule, and the presence of each boundary check.

## Known limits (Sprint 3 scope)

- Identity is the `X-User-Id` header against seeded users. Production authentication is out of scope.
- The refund is a stub that refunds the full order total. Payment capture is not modelled.
- The SLA window is 24 hours, as approved in `specs/admin-metrics_spec.md`.
- State is in memory and resets on restart.
