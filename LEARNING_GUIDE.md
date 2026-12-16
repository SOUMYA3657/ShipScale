# Learning guide

1. Start with `frontend/src/main.tsx` to see the storefront and operations route trees. Follow `frontend/src/store.tsx` into the API client and `backend/app/api.py`.
2. Read `backend/app/models.py` and the first Alembic revision. The SQLAlchemy tables describe the database shape used by services, while the revision is a historical snapshot that supports repeatable installs.
3. Trace `checkout` and `pay` in `backend/app/orders.py`. Look for the condition that reserves inventory, sorted SKU updates, the scoped idempotency keys and the state transition table.
4. Read the 100-request contention test in `backend/tests/test_commerce.py`. Modify only a local test to vary the inventory limit. Observe why testing final stock alone can miss duplicate successful allocations.
5. Compare `backend/app/catalog.py` with the cache outage test. Follow a cache key before and after an inventory adjustment.
6. Trace `record_status` to the outbox. Read `backend/app/runtime.py` and `backend/app/worker.py` to see lease recovery and idempotent receipt creation. Use the Operations tab to inspect failure states.
7. Read `backend/app/auth.py` to follow one access token from login to rotation and revocation. The frontend holds its access token in memory. The browser carries the refresh session cookie.
8. When adding a feature, update the database through a new Alembic revision, put business state changes in a service transaction, and add a regression test for whatever invariant the feature can break.
