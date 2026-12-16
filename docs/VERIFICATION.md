# Verification and benchmarks

## Functional verification

The backend suite exercised PostgreSQL 17.12 and SQLite WAL on Windows using Python 3.12.13. The contention scenario sent 100 concurrent HTTP checkout requests for five units. Five returned HTTP 201, 95 returned HTTP 409, five orders and reservations persisted, and availability reached zero. The suite also covers duplicate checkout and payment replay, payload conflicts, cross-account denial, transaction rollback, simulated decline and refund, reservation expiration, outbox retry and duplicate delivery, token rotation, and Redis failure fallback.

| Check | Result |
| --- | --- |
| Backend validation | 9 tests; 77.73% application line coverage on PostgreSQL and 91% in the order service |
| Frontend validation | TypeScript production build, ESLint, and 3 Vitest tests passed |
| Browser journeys | 3 Playwright tests passed in Chrome against both the native runtime and Docker gateway. Covered registration, guest cart merge, simulated timeout then approval, order tracking, admin authorization and audited stock changes, and 390 px mobile navigation. |
| Dependency checks | npm audit and pip-audit reported zero known vulnerabilities after updating the flagged versions |
| Database migrations | Upgraded a seeded revision-0001 database to revision 0002 on both PostgreSQL and SQLite. Alembic schema drift checks passed. |
| Docker and monitoring | The PostgreSQL, backend, frontend, Redis, RabbitMQ, relay, and Celery containers started successfully. The migration job exited successfully. Prometheus reported ShipScale up, Grafana returned the provisioned dashboard, and the worker persisted 33 notification receipts during the smoke test. |
| Live recovery drills | Catalog reads succeeded while the Redis container was stopped. A diagnostic event was still pending after two relay attempts with RabbitMQ stopped, then produced one durable notification receipt after restart. Both containers returned to healthy. |

The source repository keeps the test commands in the [README](../README.md). Compose and GitHub Actions use independent databases. See [Operations](OPERATIONS.md) for fault-injection procedures.

## Locust catalog benchmark

Measured on Windows 11 with an AMD Ryzen 5 5600H, 12 logical processors, Python 3.12.13, one Uvicorn process, PostgreSQL 17.12 and Redis 8.4.7 on the same host. No TLS or external network hop was involved. Each run used 20 seconds, a ramp of 10 users per second and think time between 80 and 250 ms. The scenario sampled a six-product catalog, an in-stock Tech filter, and a product detail with task weights 4:2:1. Product details always query the database. Measurements use the end-to-end HTTP latency recorded by Locust. Run order was 10 then 40 per mode. The 40-user Redis run inherited a warm cache from the preceding run, with a 120-second TTL for this comparison.

| Mode | Users | Requests | Req/s | Mean ms | Median ms | P95 ms | P99 ms | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Uncached | 10 | 1,021 | 56.72 | 7.06 | 6 | 12 | 42 | 0 |
| Redis cache | 10 | 1,116 | 57.31 | 5.66 | 4 | 8 | 41 | 0 |
| Uncached | 40 | 3,602 | 191.07 | 24.30 | 13 | 100 | 210 | 0 |
| Redis cache | 40 | 4,019 | 202.43 | 10.39 | 7 | 20 | 95 | 0 |

In the 40-user runs, the API recorded about 9,809 SELECT statements without cache and 604 with Redis, including housekeeping queries captured by the same instrument. The aggregate SELECT execution time divided by statement count was approximately 1.94 ms uncached and 1.38 ms cached. The warmed run recorded 3,438 hits over 3,438 cache-eligible reads. Cached peak HTTP latency was 458 ms and uncached peak was 318 ms, so this short experiment does not establish worst-case latency.

The API process ended the 40-user runs with about 83 MiB working set uncached and 85 MiB cached. It consumed about 14.4 CPU-seconds uncached and 9.0 CPU-seconds cached between the end-of-run snapshots. The samples exclude Locust, PostgreSQL, Redis and operating system memory. The filter query used `ix_products_catalog` and completed in 0.089 ms in one EXPLAIN ANALYZE execution over the seeded database. This is a small read benchmark and provides no sustained-traffic or production-capacity guarantee.

### Reproduce

Start an isolated PostgreSQL database, migrate, and seed the catalog. Start the API once without Redis and once with Redis. Disable rate limiting only in that isolated load-test run by setting `API_LIMIT_PER_MINUTE=0`. Set `CATALOG_CACHE_TTL=120` for comparable warm-cache conditions, and take `/metrics` snapshots before and after each run. Use the same region, hardware and client concurrency for comparisons.

```powershell
.\.venv\Scripts\python.exe -m pip install -r load-tests/requirements.txt
New-Item -ItemType Directory -Force benchmark-output | Out-Null
.\.venv\Scripts\python.exe -m locust -f load-tests/locustfile.py --headless --only-summary -u 10 -r 10 -t 20s --host http://127.0.0.1:8000 --csv benchmark-output/run-10
.\.venv\Scripts\python.exe -m locust -f load-tests/locustfile.py --headless --only-summary -u 40 -r 10 -t 20s --host http://127.0.0.1:8000 --csv benchmark-output/run-40
```

[Raw Locust summary CSVs and PostgreSQL query plan](benchmarks/)
