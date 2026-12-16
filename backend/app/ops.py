from collections import OrderedDict
from datetime import timedelta

from redis.exceptions import RedisError
from sqlalchemy import BigInteger, case, cast, func, select

from .catalog import availability, product_view
from .db import now
from .models import accounts, lines, orders, payments, products
from .orders import order_view


def overview(conn, days):
    today = now().date()
    start = today - timedelta(days=days - 1)
    day_buckets = OrderedDict((str(start + timedelta(days=i)), 0) for i in range(days))
    eligible = payments.c.status.in_(["succeeded", "refunded"])
    daily = conn.execute(
        select(func.date(payments.c.created_at), func.sum(payments.c.amount))
        .where(eligible, payments.c.created_at >= start)
        .group_by(func.date(payments.c.created_at))
    ).all()
    for day, cents in daily:
        day_buckets[str(day)] = cents
    state_counts = dict(conn.execute(select(orders.c.status, func.count()).group_by(orders.c.status)).all())
    recent = (
        conn.execute(
            select(orders, accounts.c.name.label("customer"))
            .join(accounts, orders.c.account_id == accounts.c.id)
            .order_by(orders.c.created_at.desc())
            .limit(5)
        )
        .mappings()
        .all()
    )
    low = (
        conn.execute(
            select(products)
            .where(products.c.active, availability <= products.c.low_threshold)
            .order_by(availability, products.c.name)
            .limit(5)
        )
        .mappings()
        .all()
    )
    top = (
        conn.execute(
            select(
                lines.c.name,
                func.sum(lines.c.quantity).label("units"),
                func.sum(lines.c.quantity * cast(lines.c.unit_price, BigInteger)).label("revenue"),
            )
            .join(orders, orders.c.id == lines.c.order_id)
            .where(
                orders.c.status.in_(["paid", "processing", "shipped", "delivered"]),
                orders.c.created_at >= start,
            )
            .group_by(lines.c.name)
            .order_by(func.sum(lines.c.quantity).desc(), lines.c.name)
            .limit(5)
        )
        .mappings()
        .all()
    )
    inventory = (
        conn.execute(
            select(
                func.count().label("total"),
                func.sum(case((availability > products.c.low_threshold, 1), else_=0)).label("in_stock"),
                func.sum(case((availability.between(1, products.c.low_threshold), 1), else_=0)).label("low"),
                func.sum(case((availability == 0, 1), else_=0)).label("out"),
            )
            .select_from(products)
            .where(products.c.active)
        )
        .mappings()
        .one()
    )
    return {
        "revenue": sum(day_buckets.values()),
        "orders": sum(state_counts.values()),
        "customers": conn.scalar(
            select(func.count()).select_from(accounts).where(accounts.c.role == "customer")
        ),
        "failed_payments": conn.scalar(
            select(func.count()).select_from(payments).where(payments.c.status == "failed")
        ),
        "series": [{"date": day, "value": amount} for day, amount in day_buckets.items()],
        "statuses": state_counts,
        "recent": order_view(conn, recent),
        "inventory": {k: v or 0 for k, v in inventory.items()},
        "low_products": [product_view(row, True) for row in low],
        "top_products": [dict(row) for row in top],
    }


def cache_status(cache):
    if not cache.redis:
        return "disabled"
    try:
        return "healthy" if cache.redis.ping() else "unavailable"
    except RedisError:
        return "unavailable"
