from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import delete, select, update

from . import orders as commerce
from .catalog import list_catalog, product_view, save_product
from .db import now
from .dependencies import admin
from .errors import missing
from .models import accounts, movements, orders, outbox, payments, products, sessions
from .ops import cache_status, overview
from .schemas import CustomerStatus, ProductInput, Stock, Transition

router = APIRouter(prefix="/api/v1/admin", tags=["administration"], dependencies=[Depends(admin)])
Page = Annotated[int, Query(ge=1, le=10000)]


@router.get("/overview")
def admin_overview(request: Request, days: Annotated[int, Query(ge=7, le=30)] = 7):
    with request.app.state.db.engine.connect() as conn:
        return overview(conn, days)


@router.get("/products")
def admin_products(request: Request, q: Annotated[str, Query(max_length=100)] = "", page: Page = 1):
    with request.app.state.db.engine.connect() as conn:
        return list_catalog(conn, q, "", None, None, False, "name", page, 25, internal=True)


@router.post("/products", status_code=201)
def admin_create_product(data: ProductInput, request: Request):
    with request.app.state.db.write() as conn:
        result = save_product(conn, data.model_dump())
    request.app.state.cache.invalidate()
    return result


@router.put("/products/{product_id}")
def admin_edit_product(product_id: str, data: ProductInput, request: Request):
    with request.app.state.db.write() as conn:
        result = save_product(conn, data.model_dump(), product_id)
    request.app.state.cache.invalidate()
    return result


@router.delete("/products/{product_id}", status_code=204)
@router.post("/products/{product_id}/restore", status_code=204)
def admin_visibility(product_id: str, request: Request):
    with request.app.state.db.write() as conn:
        if not conn.execute(
            update(products).where(products.c.id == product_id).values(active=request.method == "POST")
        ).rowcount:
            raise missing("Product")
    request.app.state.cache.invalidate()


@router.post("/products/{product_id}/stock")
def adjust_stock(product_id: str, data: Stock, request: Request):
    with request.app.state.db.write() as conn:
        result = product_view(commerce.set_stock(conn, product_id, data.delta, data.reason), True)
    request.app.state.cache.invalidate()
    return result


@router.get("/products/{product_id}/movements")
def stock_history(product_id: str, request: Request):
    with request.app.state.db.engine.connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                select(movements)
                .where(movements.c.product_id == product_id)
                .order_by(movements.c.created_at.desc())
                .limit(100)
            ).mappings()
        ]


@router.get("/orders")
def admin_orders(request: Request, status: Annotated[str, Query(max_length=24)] = "", page: Page = 1):
    with request.app.state.db.engine.connect() as conn:
        query = select(orders, accounts.c.name.label("customer")).join(accounts)
        if status:
            query = query.where(orders.c.status == status)
        query = query.order_by(orders.c.created_at.desc()).limit(25).offset((page - 1) * 25)
        return commerce.order_view(conn, conn.execute(query).mappings().all())


@router.patch("/orders/{order_id}")
def manage_order(order_id: str, data: Transition, request: Request):
    with request.app.state.db.write() as conn:
        order = commerce.get_order(conn, order_id, lock=True)
        result = commerce.order_view(conn, [commerce.change_status(conn, order, data.status)])[0]
    request.app.state.cache.invalidate()
    return result


@router.get("/payments")
def admin_payments(request: Request, status: Annotated[str, Query(max_length=20)] = "", page: Page = 1):
    with request.app.state.db.engine.connect() as conn:
        query = select(payments).order_by(payments.c.created_at.desc())
        if status:
            query = query.where(payments.c.status == status)
        return [
            commerce.payment_view(row)
            for row in conn.execute(query.limit(25).offset((page - 1) * 25)).mappings()
        ]


def customer_view(row):
    return {key: row[key] for key in ("id", "name", "email", "role", "active", "created_at")}


@router.get("/customers")
def admin_customers(request: Request, page: Page = 1):
    with request.app.state.db.engine.connect() as conn:
        query = select(accounts).where(accounts.c.role == "customer").order_by(accounts.c.created_at.desc())
        return [
            customer_view(row) for row in conn.execute(query.limit(25).offset((page - 1) * 25)).mappings()
        ]


@router.patch("/customers/{account_id}")
def admin_customer_status(account_id: str, data: CustomerStatus, request: Request):
    with request.app.state.db.write() as conn:
        result = (
            conn.execute(
                update(accounts)
                .where(accounts.c.id == account_id, accounts.c.role == "customer")
                .values(active=data.active)
                .returning(accounts)
            )
            .mappings()
            .first()
        )
        if result is None:
            raise missing("Customer")
        if not data.active:
            conn.execute(delete(sessions).where(sessions.c.account_id == account_id))
        return customer_view(result)


@router.get("/health")
def admin_health(request: Request):
    state = request.app.state
    with state.db.engine.connect() as conn:
        fields = [outbox.c.id, outbox.c.created_at, outbox.c.topic, outbox.c.attempts, outbox.c.error]
        failed = (
            conn.execute(
                select(*fields)
                .where(outbox.c.status == "failed")
                .order_by(outbox.c.created_at.desc())
                .limit(100)
            )
            .mappings()
            .all()
        )
        return {
            "database": "healthy",
            "cache": cache_status(state.cache),
            "delivery_mode": "RabbitMQ / Celery" if state.settings.broker else "Native local runner",
            "queue": state.runtime.counts(conn),
            "failed": [dict(row) for row in failed],
        }


@router.post("/tasks/{event_id}/retry", status_code=204)
def admin_retry(event_id: str, request: Request):
    with request.app.state.db.write() as conn:
        if not conn.execute(
            update(outbox)
            .where(outbox.c.id == event_id, outbox.c.status == "failed")
            .values(status="pending", attempts=0, available_at=now(), error=None, lease_token=None)
        ).rowcount:
            raise missing("Failed event")
