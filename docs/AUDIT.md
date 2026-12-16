# Engineering audit

This review covered the transactional API, PostgreSQL and SQLite migrations, worker delivery, browser storefront and administration, dependency and credential exposure, benchmarks, and release documentation.

| Area | Finding and resolution |
| --- | --- |
| Checkout and reporting | At the allowed price and quantity limits, valid order totals can exceed a signed 32-bit integer. Revision `0002` widens PostgreSQL order totals and payment amounts to 64-bit integers. Revenue reports widen line arithmetic before multiplication. A regression test covers checkout, approval, reporting, cancellation, and refund for a total above the old limit. |
| Outbox replay | Operator retries reset the attempt count. A delayed message could therefore match a later delivery with the same attempt number. A unique token now identifies each lease. The worker verifies it before writing the receipt or changing event state. The regression test replays both an old delivery and an old failure. |
| Browser and observability | The Nginx gateway sets a storefront content security policy. Swagger remains available on the local API docs route. HTTP metrics and request logs group unrecognized methods under a bounded label. |
| Responsive catalog | Browser coverage checks 320, 390, and 768 px layouts. Price controls are constrained to their columns, and the stock-filter test waits for the URL, checkbox state, and product results to agree. |
| CI and credentials | The workflow uses verified upstream commit SHAs, disables persisted checkout credentials, and scans the full Git history with a pinned Gitleaks image. CI-generated credentials are masked in logs. Ignore patterns cover local keys and package registry configuration. |
| Performance claims | The README now summarizes the measured Locust results. These are short local read tests on a seeded six-product catalog. The results support the observed cache comparison within that workload. |

## Remaining gates for a public demo

Before exposing the demo to the internet, verify TLS and trusted proxy configuration, per-client abuse controls, operator access restrictions, current container image advisories, resource headroom, and backup restoration. Use a separate fictional database and keep PostgreSQL, Redis, RabbitMQ and monitoring private. Payments and shipments remain simulated. [Deployment checklist](DEPLOYMENT.md)
