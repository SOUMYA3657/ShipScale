# Operations and troubleshooting

| Symptom | Inspect | Recovery |
| --- | --- | --- |
| Checkout returns 409 | Order history, bag quantities, and inventory movements for the SKU | Reuse the original idempotency key for an interrupted request. If inventory ran out, adjust quantity or replenish it through Inventory. |
| API returns 503 or readiness fails | API logs by X-Request-ID, migration service logs, PostgreSQL health | Restore connectivity and verify the migration revision. Retry once readiness returns. |
| Catalog is slow or stale | Redis health and cache hit, error, and miss counters | Reads fall back to PostgreSQL. A failed invalidation briefly leaves cached values until TTL expiration. |
| Outbox events accumulate | Dashboard System health, relay and worker logs, RabbitMQ health, queue state counts | Restore dependencies. After the event reaches failed state, use Retry on that event. Receipts keep duplicate deliveries from writing twice. |
| P95 rises | Grafana route, error and cache panels, PostgreSQL connection saturation and query plans | Use EXPLAIN ANALYZE against a realistic staging catalog. Compare equivalent load against the previous release before changing indexes or pool sizes. |

`/health/live` checks the web process. `/health/ready` checks the database. The metrics endpoint reports request counts, latency histograms, outbox status counts, and cache outcomes. The frontend gateway keeps the metrics endpoint on the internal network. Order actions, authentication and other API calls return an X-Request-ID. Application request logs record route templates, status, time, and request ID. Access tokens, card numbers, addresses and email are excluded from request logs.

The failure tests exercise the simulated decline, timeout, reservation expiry, Redis unavailability and broker-publish failure through injected faults. Native Windows mode persists notifications to the same database via an in-process runner. The Compose stack routes them via RabbitMQ and Celery, with retries, leases, and durable failure records in PostgreSQL. This design uses an application failure queue and operator replay. A broker-level dead-letter exchange is an optional extension.

## Configuration

`DATABASE_URL` selects the database, `JWT_SECRET` signs access tokens, `REDIS_URL` enables shared rate limits and cache, and `BROKER_URL` selects the RabbitMQ relay. `SECURE_COOKIES=true` is required on an HTTPS deployment. `CORS_ORIGINS` is a comma-separated allowlist, normally just the public origin. `CATALOG_CACHE_TTL` and `RESERVATION_MINUTES` default to 45 seconds and 15 minutes. `LOGIN_LIMIT_PER_MINUTE` and `API_LIMIT_PER_MINUTE` are per IP and fixed-window. Set either to zero only for a controlled local test. SQLite mode requires a local writable filesystem with WAL support. Keep the workspace and database private.

## Recovery drills

1. Select Simulate a timeout at checkout. A new attempt using Approve payment completes the same order without a second allocation.
2. Select Decline payment. Check that the reservation disappears in the inventory history.
3. For the container stack, stop Redis with `docker compose stop redis`, browse and check the cache status, then use `docker compose start redis`. Run this only against your development stack.
4. For the container stack, stop RabbitMQ, create a test order event, observe retries, then resume the broker. An exhausted event can be replayed through the dashboard.
5. Back up PostgreSQL before upgrades. Run restore tests in a separate database and keep backups outside the database volume.
