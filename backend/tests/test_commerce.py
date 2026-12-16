from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import func, insert, select, update

from app.auth import add_account
from app.db import now
from app.errors import DomainError
from app.models import accounts, cart, movements, notifications, orders, outbox, payments, products
from app.orders import checkout, enqueue, set_cart, set_stock
from app.runtime import MAX_ATTEMPTS
from app.seed import DEMO_ADDRESS


def token(client, name="runner"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Sample Shopper",
            "email": name + "@example.com",
            "password": uuid4().hex,
        },
    )
    assert response.status_code == 201, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def order_setup(client):
    auth = token(client)
    catalog = client.get("/api/v1/products").json()
    first = catalog["items"][0]
    assert client.put("/api/v1/cart/" + first["id"], headers=auth, json={"quantity": 1}).is_success
    created = client.post(
        "/api/v1/orders", headers={**auth, "Idempotency-Key": "checkout-test"}, json=DEMO_ADDRESS
    )
    assert created.status_code == 201, created.text
    return auth, first, created.json()


def test_auth_roles_rotation_and_logout(system):
    _, client = system
    old = token(client)
    assert client.get("/api/v1/admin/overview", headers=old).status_code == 403
    assert client.get("/api/v1/me").status_code == 401
    rotated = client.post("/api/v1/auth/refresh")
    assert rotated.is_success
    current = {"Authorization": "Bearer " + rotated.json()["access_token"]}
    assert client.get("/api/v1/me", headers=old).status_code == 401
    assert client.get("/api/v1/me", headers=current).is_success
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/me", headers=current).status_code == 401
    check = client.get("/api/v1/products?limit=0")
    assert check.status_code == 422
    assert check.json()["error"]["request_id"] == check.headers["X-Request-ID"]


def test_idempotent_checkout_and_decline_release(system):
    app, client = system
    auth, product, order = order_setup(client)
    again = client.post(
        "/api/v1/orders", headers={**auth, "Idempotency-Key": "checkout-test"}, json=DEMO_ADDRESS
    )
    assert again.json()["id"] == order["id"]
    assert (
        client.post(
            "/api/v1/orders",
            headers={**auth, "Idempotency-Key": "checkout-test"},
            json={**DEMO_ADDRESS, "city": "Denver"},
        ).status_code
        == 409
    )
    endpoint = f"/api/v1/orders/{order['id']}/payment"
    headers = {**auth, "Idempotency-Key": "same-payment"}
    failed = client.post(endpoint, headers=headers, json={"scenario": "decline"})
    assert failed.json()["order"]["status"] == "failed"
    assert client.post(endpoint, headers=headers, json={"scenario": "decline"}).json() == failed.json()
    assert client.post(endpoint, headers=headers, json={"scenario": "approve"}).status_code == 409
    assert (
        client.post(
            endpoint,
            headers=token(client, "unrelated") | {"Idempotency-Key": "not-my-order"},
            json={"scenario": "approve"},
        ).status_code
        == 404
    )
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(payments)) == 1
        assert conn.scalar(select(func.count()).select_from(orders)) == 1
        row = conn.execute(select(products).where(products.c.id == product["id"])).mappings().one()
        assert row["stock"] == product["available"] and row["reserved"] == 0


def test_timeout_retry_fulfillment_and_refund(system):
    app, client = system
    auth, _, order = order_setup(client)
    route = f"/api/v1/orders/{order['id']}"
    timed = client.post(
        route + "/payment", headers={**auth, "Idempotency-Key": "timeout-key"}, json={"scenario": "timeout"}
    )
    assert timed.json()["payment"]["status"] == "timeout"
    paid = client.post(
        route + "/payment", headers={**auth, "Idempotency-Key": "approval-key"}, json={"scenario": "approve"}
    )
    assert paid.json()["order"]["status"] == "paid"
    password = uuid4().hex
    with app.state.db.write() as conn:
        add_account(conn, "operator@example.com", "Shop Operator", password, "admin")
    opened = client.post("/api/v1/auth/login", json={"email": "operator@example.com", "password": password})
    admin = {"Authorization": "Bearer " + opened.json()["access_token"]}
    admin_route = "/api/v1/admin/orders/" + order["id"]
    assert client.patch(admin_route, headers=admin, json={"status": "shipped"}).status_code == 409
    overview = client.get("/api/v1/admin/overview?days=7", headers=admin)
    assert overview.json()["revenue"] == order["total"]
    for state in ("processing", "shipped", "delivered"):
        changed = client.patch(admin_route, headers=admin, json={"status": state})
        assert changed.json()["status"] == state
    assert client.get(route, headers=auth).json()["shipment"]["tracking"].startswith("SG-")
    auth, product, another = order_setup_for_refund(client)
    endpoint = f"/api/v1/orders/{another['id']}"
    assert client.post(
        endpoint + "/payment",
        headers={**auth, "Idempotency-Key": "approval-key"},
        json={"scenario": "approve"},
    ).is_success
    assert client.post(endpoint + "/cancel", headers=auth).json()["status"] == "cancelled"
    assert client.post(endpoint + "/cancel", headers=auth).status_code == 409
    rows = client.get("/api/v1/admin/payments?status=refunded", headers=admin).json()
    assert len(rows) == 1 and rows[0]["amount"] == -another["total"]
    assert client.get("/api/v1/products/" + product["slug"]).json()["available"] == product["available"]


def test_large_totals_survive_checkout_payment_reporting_and_refund(system):
    app, client = system
    buyer = token(client)
    product_id = client.get("/api/v1/products").json()["items"][0]["id"]
    password = uuid4().hex
    with app.state.db.write() as conn:
        conn.execute(update(products).where(products.c.id == product_id).values(price=100_000_000, stock=100))
        add_account(conn, "reporting@example.com", "Reporting Operator", password, "admin")
    added = client.put(f"/api/v1/cart/{product_id}", headers=buyer, json={"quantity": 99})
    expected = 9_900_000_000
    assert added.json()["total"] == expected
    created = client.post(
        "/api/v1/orders", headers=buyer | {"Idempotency-Key": "large-order"}, json=DEMO_ADDRESS
    )
    assert created.status_code == 201, created.text
    endpoint = f"/api/v1/orders/{created.json()['id']}"
    paid = client.post(
        f"{endpoint}/payment",
        headers=buyer | {"Idempotency-Key": "large-payment"},
        json={"scenario": "approve"},
    )
    assert paid.json()["payment"]["amount"] == expected
    login = client.post("/api/v1/auth/login", json={"email": "reporting@example.com", "password": password})
    admin = {"Authorization": "Bearer " + login.json()["access_token"]}
    overview = client.get("/api/v1/admin/overview", headers=admin).json()
    assert overview["revenue"] == expected
    assert overview["top_products"][0]["revenue"] == expected
    assert client.post(f"{endpoint}/cancel", headers=buyer).status_code == 200
    refund = client.get("/api/v1/admin/payments?status=refunded", headers=admin).json()
    assert refund[0]["amount"] == -expected


def order_setup_for_refund(client):
    auth = token(client, "refund")
    product = client.get("/api/v1/products").json()["items"][0]
    assert client.put("/api/v1/cart/" + product["id"], headers=auth, json={"quantity": 1}).is_success
    order = client.post(
        "/api/v1/orders", headers={**auth, "Idempotency-Key": "refund-order"}, json=DEMO_ADDRESS
    )
    assert order.status_code == 201
    return auth, product, order.json()


def test_rollback_when_second_reservation_fails(system):
    app, _ = system
    db = app.state.db
    with db.write() as conn:
        shopper = add_account(conn, "atomic@example.com", "Atomic Tester", uuid4().hex)["id"]
        rows = (
            conn.execute(select(products).where(products.c.stock > 10).order_by(products.c.id))
            .mappings()
            .all()[:2]
        )
        for row in rows:
            set_cart(conn, shopper, row["id"], 1)
        set_stock(conn, rows[1]["id"], -rows[1]["stock"], "External stock adjustment")
    try:
        with db.write() as conn:
            checkout(conn, shopper, "atomic-rollback", DEMO_ADDRESS, 15)
    except DomainError as error:
        assert error.status == 409
    else:
        raise AssertionError("Checkout should have failed")
    with db.engine.connect() as conn:
        assert conn.scalar(select(products.c.reserved).where(products.c.id == rows[0]["id"])) == 0
        assert conn.scalar(select(func.count()).select_from(orders)) == 0
        assert conn.scalar(select(func.count()).select_from(cart)) == 2


def test_hundred_concurrent_checkouts_allocate_five(system):
    app, client = system
    db = app.state.db
    buyer_ids = [uuid4().hex for _ in range(100)]
    with db.write() as conn:
        target = conn.execute(select(products).where(products.c.sku == "SS-001")).mappings().one()
        product = target["id"]
        set_stock(conn, product, 5 - target["stock"], "Contention test")
        buyers = [
            {
                "id": user,
                "email": f"buyer{i}@example.com",
                "name": "Test Buyer",
                "password": "fixture-only",
            }
            for i, user in enumerate(buyer_ids)
        ]
        conn.execute(insert(accounts), buyers)
        conn.execute(
            insert(cart), [{"account_id": user, "product_id": product, "quantity": 1} for user in buyer_ids]
        )
        tokens = [
            app.state.auth.issue(conn, {**buyer, "role": "customer"})[0]["access_token"] for buyer in buyers
        ]
    start = Barrier(100)

    def purchase(access_token):
        start.wait(timeout=10)
        response = client.post(
            "/api/v1/orders",
            json=DEMO_ADDRESS,
            headers={"Idempotency-Key": "contention-key", "Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code in {201, 409}, response.text
        return response.status_code == 201

    with ThreadPoolExecutor(max_workers=100) as executor:
        results = list(executor.map(purchase, tokens))
    assert sum(results) == 5
    with db.engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(orders)) == 5
        assert conn.scalar(select(products.c.reserved).where(products.c.id == product)) == 5
        assert (
            conn.scalar(select(func.sum(movements.c.reserved_delta)).where(movements.c.product_id == product))
            == 5
        )


def test_expiration_outbox_retry_and_duplicate_delivery(system):
    app, client = system
    _, _, order = order_setup(client)
    db, runtime = app.state.db, app.state.runtime
    with db.write() as conn:
        conn.execute(
            update(orders).where(orders.c.id == order["id"]).values(expires_at=now() - timedelta(seconds=1))
        )
    runtime.tick()
    with db.write() as conn:
        assert conn.scalar(select(orders.c.status).where(orders.c.id == order["id"])) == "cancelled"
        enqueue(conn, "test.failure", order_id=order["id"])

    failed_claims = []

    def unavailable(*claim):
        failed_claims.append(claim)
        raise ConnectionError("simulated broker failure")

    for attempt in range(1, MAX_ATTEMPTS + 1):
        runtime.tick(unavailable)
        with db.write() as conn:
            event = conn.execute(select(outbox).where(outbox.c.topic == "test.failure")).mappings().one()
            assert event["attempts"] == attempt
            assert event["status"] == ("failed" if attempt == MAX_ATTEMPTS else "pending")
            conn.execute(update(outbox).where(outbox.c.id == event["id"]).values(available_at=now()))
    with db.write() as conn:
        conn.execute(update(outbox).where(outbox.c.id == event["id"]).values(attempts=0, status="pending"))
    claim = runtime.claim()
    assert claim[:2] == failed_claims[0][:2]
    runtime.deliver(*failed_claims[0])
    runtime.failed(*failed_claims[0], ConnectionError())
    with db.engine.connect() as conn:
        assert conn.scalar(select(outbox.c.status).where(outbox.c.id == event["id"])) == "leased"
        assert conn.scalar(select(notifications.c.id).where(notifications.c.outbox_id == event["id"])) is None
    runtime.deliver(*claim)
    runtime.deliver(*claim)
    with db.engine.connect() as conn:
        assert (
            conn.scalar(
                select(func.count())
                .select_from(notifications)
                .where(notifications.c.outbox_id == event["id"])
            )
            == 1
        )
    assert "shipscale_outbox_events" in client.get("/metrics").text
