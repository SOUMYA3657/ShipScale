# ShipScale

ShipScale is an e-commerce and distributed order management portfolio project by Soumyadip Paria. It combines a responsive customer storefront and a role-protected operations dashboard with a transactional ordering API. Customers can shop, reserve stock, simulate payment and track shipments. Administrators can edit products, adjust inventory, fulfill orders and review simulated revenue and background delivery.

[CI runs](https://github.com/SOUMYA3657/ShipScale/actions) · [Five-minute demo](DEMO_GUIDE.md) · [Engineering audit](docs/AUDIT.md)

## Verified results

- **Inventory consistency** — 100 concurrent checkout requests competed for five units on PostgreSQL. Five succeeded, 95 returned HTTP 409, and no units were oversold.
- **Recovery** — catalog reads continued with Redis stopped. After a RabbitMQ restart, a queued event recovered and produced one durable notification receipt.
- **Catalog performance** — the same local Locust workload compared PostgreSQL reads with Redis-backed catalog reads.

| Mode | Simulated users | Requests | Requests/s | p95 | p99 | Error rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Uncached | 40 | 3,602 | 191.07 | 100 ms | 210 ms | 0% |
| Redis cache | 40 | 4,019 | 202.43 | 20 ms | 95 ms | 0% |

Each run lasted 20 seconds on one Windows host with six seeded products. The cached run used a warm Redis cache. [Test commands, benchmark setup, and raw results](docs/VERIFICATION.md)

## Screenshots

![ShipScale storefront](docs/screenshots/storefront.jpg)

![ShipScale operations dashboard](docs/screenshots/operations.jpg)

[Mobile storefront screenshot](docs/screenshots/mobile.jpg)

## Run locally

### Docker Compose

Install Docker Desktop with the Linux engine and use PowerShell 7 on Windows. Run from the repository root.

```powershell
pwsh -File scripts/init-env.ps1
docker compose up --build -d --wait
docker compose exec backend python -m app.seed --history
docker compose exec backend python -m app.seed --admin-only --admin you@example.com
```

The last command prompts for a password of at least 12 characters. Open the [storefront](http://127.0.0.1:8080/), [operations dashboard](http://127.0.0.1:8080/admin), or [OpenAPI documentation](http://127.0.0.1:8080/docs). The seed is optional for a clean catalog and uses fictional customer identities. Use `docker compose --profile monitoring up -d` for [Grafana](http://127.0.0.1:3000), whose local password is generated in `.env`. Run `docker compose --profile monitoring down` to stop. Named data volumes persist.

### Windows native fallback

Use Python 3.12, Node 24 and PowerShell 7. The quick start uses an isolated project environment, SQLite WAL and an in-process notification runner. To use an installed Chrome with Playwright, set `PLAYWRIGHT_CHROME_PATH`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm --prefix frontend ci
pwsh -File scripts/start-native.ps1

Push-Location backend
..\.venv\Scripts\python.exe -m app.seed --admin-only --admin you@example.com
Pop-Location
```

Open the [storefront](http://127.0.0.1:5173/), [operations dashboard](http://127.0.0.1:5173/admin), or [API documentation](http://127.0.0.1:8000/docs). Register as a customer with a fictional email address and use your generated administrator password for Operations. Run `pwsh -File scripts/stop-native.ps1` to stop. Native logs and the signing key are stored in ignored `.local`.

## Architecture and testing

React, TypeScript, Vite and TanStack Query call a versioned FastAPI API. SQLAlchemy and Alembic persist data to PostgreSQL. An atomic inventory update reserves against current available units, with constraints as a second line of defense. Independent order and payment idempotency keys, append-only inventory movements, an explicit order state machine and a database-backed outbox preserve consistency. Redis caches catalog pages. RabbitMQ and Celery provide the separate notification runner in Compose. Prometheus scrapes bounded route metrics and Grafana displays them.

```mermaid
flowchart LR
    Web["React storefront and operations"] --> API["FastAPI"]
    API --> PG[("PostgreSQL")]
    API --> Redis[("Redis")]
    PG --> Relay["Transactional outbox relay"]
    Relay --> Rabbit["RabbitMQ"]
    Rabbit --> Celery["Celery worker"]
    Celery --> PG
    Prometheus --> API
    Grafana --> Prometheus
```

- [Architecture, ER diagram, workflows and decisions](docs/ARCHITECTURE.md)
- [Verification and benchmark results](docs/VERIFICATION.md)
- [Operations and troubleshooting](docs/OPERATIONS.md)
- [AWS deployment and GitHub publishing](docs/DEPLOYMENT.md)
- [Five-minute demonstration](DEMO_GUIDE.md) · [Learning guide](LEARNING_GUIDE.md) · [Interview guide](INTERVIEW_GUIDE.md) · [Resume points](RESUME_POINTS.md)

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m ruff check .
..\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
Pop-Location
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend exec -- playwright install chromium
npm --prefix frontend run test:e2e
```

Set `TEST_DATABASE_URL` to a dedicated PostgreSQL database where the account can create schemas. The suite creates a random schema per test and removes those schemas at teardown. Playwright uses the running storefront and seeded test data. Set `TEST_ADMIN_EMAIL` and `TEST_ADMIN_PASSWORD` for the admin browser test. Run browser tests on a disposable demo database because they create orders and adjust inventory.

## API examples

```text
GET /api/v1/products?category=Tech&stocked=true&sort=price-asc&page=1
PUT /api/v1/cart/{product_id}
POST /api/v1/orders
POST /api/v1/orders/{order_id}/payment
GET /api/v1/orders/{order_id}
GET /api/v1/admin/overview?days=7
```

Cart writes accept `{"quantity": 1}`. Checkout accepts a delivery address and an `Idempotency-Key` header. Simulated payment accepts `{"scenario": "approve"}`, with its own idempotency key. Use the access token from login or registration as an Authorization bearer token. Order reads are restricted to the owner, with separate operations endpoints for administrators.

## Scope

ShipScale models one fulfillment pool and lists variants as separate SKUs. It supports one simulated shipment per order, USD cents, and a stock history. No live carrier, card, email or SMS integration is configured. The native runner is intended for development. The deployment guide describes a single-host demonstration topology and a managed-service upgrade path.

[Soumyadip Paria on GitHub](https://github.com/SOUMYA3657) · [LinkedIn](https://www.linkedin.com/in/soumyadip-paria-331072291/)

[MIT license](LICENSE) · [Asset credits](docs/ASSETS.md)
