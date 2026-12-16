# ShipScale architecture

ShipScale is a modular monolith. React routes cover the public shop and the administrator workspace. Nginx serves Vite's output and forwards API requests to FastAPI. API handlers enforce identity and validate inputs. SQLAlchemy services own state changes, and PostgreSQL is the source of truth. Redis accelerates catalog reads and limits request bursts. A durable PostgreSQL outbox relays jobs via RabbitMQ to Celery, with persisted receipts and failed-event states.

```mermaid
flowchart LR
  Store[React storefront] --> API[FastAPI]
  Admin[React operations] --> API
  API --> DB[(PostgreSQL)]
  API --> Cache[(Redis)]
  DB --> Relay[Outbox relay]
  Relay --> MQ[RabbitMQ]
  MQ --> Worker[Celery worker]
  Worker --> DB
  Prom[Prometheus] --> API
  Graf[Grafana] --> Prom
```

```mermaid
erDiagram
  ACCOUNT ||--o{ ADDRESS : owns
  ACCOUNT ||--o{ REFRESH_SESSION : authorizes
  ACCOUNT ||--o{ CART_LINE : owns
  ACCOUNT ||--o{ CUSTOMER_ORDER : places
  PRODUCT ||--o{ CART_LINE : references
  PRODUCT ||--o{ INVENTORY_MOVEMENT : records
  PRODUCT ||--o{ ORDER_LINE : references
  CUSTOMER_ORDER ||--|{ ORDER_LINE : captures
  CUSTOMER_ORDER ||--o{ PAYMENT : attempts
  CUSTOMER_ORDER ||--o{ ORDER_EVENT : records
  CUSTOMER_ORDER ||--o| SHIPMENT : fulfills
  OUTBOX ||--o| NOTIFICATION : materializes
```

```mermaid
sequenceDiagram
  participant C as Customer
  participant A as API
  participant D as Database
  participant W as Worker
  C->>A: Checkout with idempotency key
  A->>D: Lock account, reserve stock, snapshot order and add outbox event
  D-->>A: Commit
  A-->>C: Payment pending order
  C->>A: Simulate payment with another idempotency key
  A->>D: Lock order, persist attempt, consume or release reservation
  D-->>A: Commit
  A-->>C: Order and payment status
  W->>D: Consume durable outbox event and persist notification
```

## Roadmap and acceptance

1. Establish migration, local seed, catalog, identity and administrator permissions.
2. Keep checkout atomic, then prove five allocations from 100 contenders for five units. Replay order and payment requests and verify their keys do not produce extra rows. Force a failed cart and payment to exercise rollback and compensation.
3. Connect the catalog, cart, checkout, order tracking and operations screens to the API. Exercise the customer and admin flows with browser tests, including a mobile viewport.
4. Run lint, type checks, API integration tests, Compose validation and controlled read load. Publish measured local results with environment details. Verify broker and database integration separately when the runtime is available.
5. Document local operations, AWS sizing, and a recruiter walkthrough. Public publishing and paid deployment require the owner's approval.

## Architecture decisions

| Decision | Reason and trade-off |
| --- | --- |
| Keep a modular monolith | Inventory, payments and orders share transactions. Extracting services would require distributed coordination and is deferred until scaling evidence justifies it. |
| PostgreSQL for full-stack mode | Constraints, transactional writes, consistent indexes and concurrent row locks. SQLite WAL is a local fallback with one writer and has different contention behavior. |
| Conditional stock updates | Reserve against current available quantity in SKU order. Confirmation consumes physical units and reserved units together. Expiration, decline and cancellation release reservations in the order transaction. |
| Redis cache-aside with versioned keys | Bump the generation after product or stock mutations. If invalidation fails, entries age out by TTL. Checkout always validates authoritative rows. |
| Transactional outbox | Persist the intent in the same transaction as the domain change. Leases, retries and unique delivery receipts tolerate duplicate deliveries. Broker acknowledgments do not provide exactly-once execution. |
| Celery over RabbitMQ | The relay and workers scale separately. The outbox records exhausted deliveries for inspection and explicit replay. |
| Single VM demonstration | A VM can run the same Compose stack cheaply relative to managed components. ECS, RDS and ElastiCache are the upgrade path when availability needs justify them. |

Use integer USD cents throughout. Order totals, payment amounts, and reporting arithmetic support 64-bit values. Order lines preserve product names and unit prices at checkout. Catalog queries use bounded pages and indexes for active category and sorting. Orders have account and creation-time indexes and load lines and tracking data in bulk. Payment attempts have their own scoped keys. Each outbox claim has its own lease token so a delayed message from an earlier attempt cannot alter a later lease. Metadata exposed by the admin API is role-checked on the server.

## Future work

- Add tests with larger catalogs and mixed browse and checkout traffic before changing search indexes or database pool size.
- Model multiple warehouses and separate fulfillment allocations only when stock can ship from more than one location.
- Add carrier and payment adapters behind the existing service boundaries if the project moves beyond simulation. Use provider idempotency keys and durable webhook processing.
- Add staging backups and restoration drills, then evaluate the managed AWS topology against observed bottlenecks and recovery goals.
