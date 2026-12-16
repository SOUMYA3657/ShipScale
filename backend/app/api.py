from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import delete, func, insert, select, update

from . import orders as commerce
from .auth import REFRESH_AGE, account_view, add_account, digest
from .catalog import list_catalog, product_view
from .dependencies import me
from .errors import DomainError, conflict, missing
from .models import accounts, addresses, orders, products, sessions
from .schemas import Address, CartQuantity, Credentials, Pay, Profile, Registration

router = APIRouter(prefix="/api/v1", tags=["storefront"])
COOKIE = "shipscale_session"
Key = Annotated[
    str, Header(alias="Idempotency-Key", min_length=8, max_length=128, pattern=r"^[A-Za-z0-9:_-]+$")
]


def session_cookie(request, response, token):
    response.set_cookie(
        COOKIE,
        token,
        max_age=REFRESH_AGE,
        httponly=True,
        secure=request.app.state.settings.secure_cookies,
        samesite="strict",
        path="/api/v1/auth",
    )


@router.post("/auth/register", status_code=201)
def register(data: Registration, request: Request, response: Response):
    with request.app.state.db.write() as conn:
        row = add_account(conn, data.email, data.name, data.password)
        result, token = request.app.state.auth.issue(conn, row)
    session_cookie(request, response, token)
    return result


@router.post("/auth/login")
def login(data: Credentials, request: Request, response: Response):
    state = request.app.state
    with state.db.engine.connect() as conn:
        row = state.auth.login(conn, data.email, data.password)
    with state.db.write() as conn:
        result, token = state.auth.issue(conn, row)
    session_cookie(request, response, token)
    return result


@router.post("/auth/refresh")
def refresh(request: Request, response: Response):
    with request.app.state.db.write() as conn:
        result, token = request.app.state.auth.refresh(conn, request.cookies.get(COOKIE, ""))
    session_cookie(request, response, token)
    return result


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with request.app.state.db.write() as conn:
            conn.execute(delete(sessions).where(sessions.c.id == digest(token)))
    response.delete_cookie(COOKIE, path="/api/v1/auth")


@router.get("/me")
def get_me(account=Depends(me)):
    return account_view(account)


@router.patch("/me")
def update_me(data: Profile, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        row = (
            conn.execute(
                update(accounts)
                .where(accounts.c.id == account["id"])
                .values(name=data.name)
                .returning(accounts)
            )
            .mappings()
            .one()
        )
        return account_view(row)


@router.get("/addresses")
def list_addresses(request: Request, account=Depends(me)):
    with request.app.state.db.engine.connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                select(addresses.c.id, addresses.c.details)
                .where(addresses.c.account_id == account["id"])
                .order_by(addresses.c.id)
            ).mappings()
        ]


@router.post("/addresses", status_code=201)
def create_address(data: Address, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        commerce.lock_account(conn, account["id"])
        if (
            conn.scalar(
                select(func.count()).select_from(addresses).where(addresses.c.account_id == account["id"])
            )
            >= 12
        ):
            raise conflict("You can save up to 12 addresses.")
        row = (
            conn.execute(
                insert(addresses)
                .values(account_id=account["id"], details=data.model_dump())
                .returning(addresses.c.id, addresses.c.details)
            )
            .mappings()
            .one()
        )
        return dict(row)


@router.put("/addresses/{address_id}")
def update_address(address_id: str, data: Address, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        row = (
            conn.execute(
                update(addresses)
                .where(addresses.c.id == address_id, addresses.c.account_id == account["id"])
                .values(details=data.model_dump())
                .returning(addresses.c.id, addresses.c.details)
            )
            .mappings()
            .first()
        )
        if not row:
            raise missing("Address")
        return dict(row)


@router.delete("/addresses/{address_id}", status_code=204)
def remove_address(address_id: str, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        if not conn.execute(
            delete(addresses).where(addresses.c.id == address_id, addresses.c.account_id == account["id"])
        ).rowcount:
            raise missing("Address")


@router.get("/products")
def catalog(
    request: Request,
    q: Annotated[str, Query(max_length=100)] = "",
    category: Annotated[str, Query(max_length=48)] = "",
    min_price: Annotated[int | None, Query(ge=0)] = None,
    max_price: Annotated[int | None, Query(ge=0)] = None,
    stocked: bool = False,
    sort: Literal["featured", "new", "price-asc", "price-desc", "name"] = "featured",
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 12,
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise DomainError(422, "invalid_range", "Minimum price must be lower than maximum price.")
    args = (q.strip(), category, min_price, max_price, stocked, sort, page, limit)

    def fetch():
        with request.app.state.db.engine.connect() as conn:
            return list_catalog(conn, *args)

    return request.app.state.cache.get(args, fetch)


@router.get("/products/{slug}")
def product(slug: str, request: Request):
    with request.app.state.db.engine.connect() as conn:
        row = (
            conn.execute(select(products).where(products.c.slug == slug, products.c.active))
            .mappings()
            .first()
        )
        if row is None:
            raise missing("Product")
        return product_view(row)


@router.get("/cart")
def get_cart(request: Request, account=Depends(me)):
    with request.app.state.db.engine.connect() as conn:
        return commerce.cart_view(conn, account["id"])


@router.put("/cart/{product_id}")
def update_cart(product_id: str, data: CartQuantity, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        return commerce.set_cart(conn, account["id"], product_id, data.quantity)


@router.post("/orders", status_code=201)
def checkout(data: Address, key: Key, request: Request, account=Depends(me)):
    state = request.app.state
    with state.db.write() as conn:
        result = commerce.checkout(
            conn, account["id"], key, data.model_dump(), state.settings.reservation_minutes
        )
    state.cache.invalidate()
    return result


@router.get("/orders")
def list_orders(request: Request, page: Annotated[int, Query(ge=1, le=10000)] = 1, account=Depends(me)):
    with request.app.state.db.engine.connect() as conn:
        query = (
            select(orders).where(orders.c.account_id == account["id"]).order_by(orders.c.created_at.desc())
        )
        return commerce.order_view(
            conn, conn.execute(query.limit(25).offset((page - 1) * 25)).mappings().all()
        )


@router.get("/orders/{order_id}")
def get_order(order_id: str, request: Request, account=Depends(me)):
    with request.app.state.db.engine.connect() as conn:
        return commerce.order_view(conn, [commerce.get_order(conn, order_id, account["id"])])[0]


@router.post("/orders/{order_id}/payment")
def pay(order_id: str, data: Pay, key: Key, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        result = commerce.pay(conn, order_id, account["id"], key, data.scenario)
    request.app.state.cache.invalidate()
    return result


@router.post("/orders/{order_id}/cancel")
def cancel(order_id: str, request: Request, account=Depends(me)):
    with request.app.state.db.write() as conn:
        row = commerce.get_order(conn, order_id, account["id"], lock=True)
        if row["status"] not in {"payment_pending", "paid"}:
            raise conflict("This order can no longer be cancelled online.")
        result = commerce.order_view(conn, [commerce.change_status(conn, row, "cancelled")])[0]
    request.app.state.cache.invalidate()
    return result
