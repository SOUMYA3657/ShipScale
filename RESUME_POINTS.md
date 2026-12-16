# Resume points

**ShipScale | FastAPI, PostgreSQL, React, Redis, RabbitMQ, Celery**

- Built a full-stack e-commerce and fulfillment platform with FastAPI, PostgreSQL, React, and TypeScript. Implemented atomic stock reservations and verified that 100 concurrent checkout requests allocated exactly five available units with zero overselling.
- Designed idempotent checkout and payment APIs and a transactional outbox with RabbitMQ, Celery, retry backoff, and duplicate-safe delivery. Verified that a queued event persisted exactly one notification receipt after a broker restart.
- Added Redis catalog caching and Prometheus/Grafana monitoring. Reduced p95 latency from 100 ms to 20 ms in a reproducible 40-user Locust read benchmark, with zero request errors in either run.
