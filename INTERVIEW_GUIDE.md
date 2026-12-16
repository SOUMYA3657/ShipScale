# Interview guide

ShipScale demonstrates the guarantees behind an order, from the server accepting an authenticated cart to the warehouse marking a shipment delivered. The React storefront and operations routes share an API but enforce different permissions at the server.

## How the system works

**What guarantees stock consistency?** Checkout locks a shopper's account row to serialize changes to the cart and purchase key, and performs a conditional stock reservation against each product. SKUs are updated in the same order for every checkout. A database check constraint enforces nonnegative reserved units and ensures physical stock covers reserved units. Every reservation succeeds in a single transaction, or the transaction rolls back. PostgreSQL row locking permits unrelated SKUs to proceed concurrently. SQLite fallback acquires a write reservation up front and serializes writers.

**Why two idempotency keys?** An order slot is scoped by account and a payment attempt by order. Checkout binds the order key to the shipping payload and the cart snapshot created on first success. Payment binds the attempt key to its scenario. Repeating a key retrieves the existing record. Reusing it for an inconsistent payload returns a conflict. Distinct payment keys after timeout model a new attempt. The order lock allows only one successful transition from payment pending.

**What happens after payment?** A success decreases both on-hand and reserved quantities. A terminal decline or expiration decreases reservations. Cancellation before shipping can restore inventory after approval and write a simulated refund ledger entry. Shipment tracking is a stored fulfillment state and chronological history.

**What if a message is sent twice or a broker disappears?** The original transaction writes an outbox entry. A separate relay claims it via a lease and publishes the event identifiers. A worker writes a unique notification receipt and marks the outbox complete together. Abandoned leases and publish failures become eligible for retries, and repeated failures can be replayed from the operations dashboard. The system assumes at-least-once delivery.

**How is cache consistency handled?** Redis caches filtered catalog pages by an argument signature and a generation marker. A write bumps the generation after commit. In-flight readers can only fill their prior generation. If Redis cannot be reached, inventory remains authoritative in PostgreSQL and stale catalog entries expire by TTL. Search currently uses bounded substring queries. For a much larger catalog, measure selectivity and consider a PostgreSQL trigram index.

**How does authentication work?** Argon2 hashes passwords. Short-lived access JWTs use an active database refresh-session identifier, so logout or rotation invalidates prior tokens. The refresh cookie is HttpOnly and SameSite Strict. The server checks role and order ownership and uses parameterized queries. Deployment should use secure cookies on HTTPS.

**What would you change for higher availability?** Measure connection saturation, broker backlog and cache hit rates first. Replace the single-host deployment with separate ECS application tasks, RDS, ElastiCache and a managed broker when availability warrants the expense. Keep transactions in one bounded service unless a new requirement justifies splitting them.

**What was measured?** Explain the contention test and the Locust test separately. The former checks correctness under simultaneous requests. The latter measures a seeded catalog and locally generated read traffic. See [actual measurements and coverage](docs/VERIFICATION.md).
