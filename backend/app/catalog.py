import hashlib
import json
import re
from uuid import uuid4

from prometheus_client import Counter
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError

from .errors import conflict, missing
from .models import categories, products

cache_count = Counter("shipscale_catalog_cache_total", "Catalog cache outcomes", ["outcome"])
availability = products.c.stock - products.c.reserved
PRODUCT_FIELDS = (
    "id",
    "sku",
    "slug",
    "name",
    "category",
    "variant",
    "description",
    "image",
    "price",
    "low_threshold",
    "active",
)


def product_view(row, internal=False):
    result = {key: row[key] for key in PRODUCT_FIELDS}
    result["available"] = row["stock"] - row["reserved"]
    if internal:
        result.update(stock=row["stock"], reserved=row["reserved"])
    return result


class CatalogCache:
    namespace = "shipscale:catalog:generation"

    def __init__(self, url, ttl):
        self.redis = Redis.from_url(url, socket_timeout=0.35, socket_connect_timeout=0.35) if url else None
        self.ttl = ttl

    def key(self, args):
        generation = self.redis.get(self.namespace)
        signature = hashlib.sha256(repr(args).encode()).hexdigest()
        return f"shipscale:catalog:{generation!r}:{signature}"

    def get(self, args, fetch):
        if not self.redis:
            cache_count.labels("disabled").inc()
            return fetch()
        key = None
        try:
            key = self.key(args)
            if cached := self.redis.get(key):
                cache_count.labels("hit").inc()
                return json.loads(cached)
            cache_count.labels("miss").inc()
        except (RedisError, ValueError):
            cache_count.labels("error").inc()
        value = fetch()
        if key:
            try:
                self.redis.setex(key, self.ttl, json.dumps(value))
            except RedisError:
                cache_count.labels("error").inc()
        return value

    def invalidate(self):
        if self.redis:
            try:
                self.redis.set(self.namespace, uuid4().hex)
            except RedisError:
                cache_count.labels("error").inc()


def list_catalog(conn, q, category, min_price, max_price, stocked, sort, page, limit, internal=False):
    conditions = [] if internal else [products.c.active]
    if q:
        search = "%" + q.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        conditions.append(
            products.c.name.ilike(search, escape="!")
            | products.c.sku.ilike(search, escape="!")
            | products.c.description.ilike(search, escape="!")
        )
    if category:
        conditions.append(products.c.category == category)
    if min_price is not None:
        conditions.append(products.c.price >= min_price)
    if max_price is not None:
        conditions.append(products.c.price <= max_price)
    if stocked:
        conditions.append(availability > 0)
    order = {
        "new": [products.c.created_at.desc()],
        "price-asc": [products.c.price],
        "price-desc": [products.c.price.desc()],
        "name": [products.c.name],
        "featured": [products.c.created_at],
    }[sort]
    statement = select(products).where(*conditions).order_by(*order, products.c.slug)
    rows = conn.execute(statement.limit(limit).offset((page - 1) * limit)).mappings()
    total = conn.scalar(select(func.count()).select_from(products).where(*conditions))
    labels = conn.scalars(select(categories.c.name).order_by(categories.c.name)).all()
    return {
        "items": [product_view(row, internal) for row in rows],
        "total": total,
        "page": page,
        "limit": limit,
        "categories": list(labels),
    }


def save_product(conn, data, product_id=None):
    category = data["category"]
    if not conn.scalar(select(categories.c.name).where(categories.c.name == category)):
        try:
            with conn.begin_nested():
                conn.execute(insert(categories).values(name=category))
        except IntegrityError:
            pass  # Another administrator created the category while this request was waiting.
    try:
        with conn.begin_nested():
            if product_id:
                row = (
                    conn.execute(
                        update(products).where(products.c.id == product_id).values(**data).returning(products)
                    )
                    .mappings()
                    .first()
                )
            else:
                slug = re.sub(r"[^a-z0-9]+", "-", data["name"].lower()).strip("-")[:120] or "product"
                row = (
                    conn.execute(
                        insert(products)
                        .values(**data, slug=f"{slug}-{data['sku'].lower()}")
                        .returning(products)
                    )
                    .mappings()
                    .one()
                )
    except IntegrityError as error:
        raise conflict("That SKU or product slug is already in use.") from error
    if row is None:
        raise missing("Product")
    return product_view(row, True)
