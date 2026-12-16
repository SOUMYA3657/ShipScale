# Resume points

**ShipScale | FastAPI, PostgreSQL, React, Redis, RabbitMQ, Celery**

- Built a role-protected e-commerce and order operations platform with a React and TypeScript frontend, FastAPI APIs, and PostgreSQL persistence.
- Implemented atomic stock reservations and order state transitions with compensating inventory updates. Verified that 100 competing checkout requests allocated exactly five available units.
- Added idempotency keys for checkout and payment, plus a transactional outbox with leased delivery, retry backoff and duplicate-safe notification receipts.
- Instrumented request latency, database statement latency, cache outcomes and outbox backlog with Prometheus metrics and a provisioned Grafana dashboard.
- Automated order lifecycle, role authorization, cache failure and browser journey tests, including a responsive mobile storefront.
