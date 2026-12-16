from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)

from .db import new_id, now

metadata = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
    }
)


def id_column():
    return Column("id", String(32), primary_key=True, default=new_id)


def foreign(name, target, **kwargs):
    return Column(name, String(32), ForeignKey(target), nullable=False, **kwargs)


def created():
    return Column("created_at", DateTime, nullable=False, default=now)


accounts = Table(
    "accounts",
    metadata,
    id_column(),
    created(),
    Column("email", String(254), unique=True, nullable=False),
    Column("name", String(100), nullable=False),
    Column("password", String(255), nullable=False),
    Column("role", String(16), nullable=False, default="customer"),
    Column("active", Boolean, nullable=False, default=True),
)

addresses = Table(
    "addresses",
    metadata,
    id_column(),
    foreign("account_id", "accounts.id", index=True),
    Column("details", JSON, nullable=False),
)

sessions = Table(
    "refresh_sessions",
    metadata,
    Column("id", String(64), primary_key=True),
    foreign("account_id", "accounts.id", index=True),
    Column("expires_at", DateTime, nullable=False, index=True),
)

categories = Table("categories", metadata, Column("name", String(48), primary_key=True))

products = Table(
    "products",
    metadata,
    id_column(),
    created(),
    Column("sku", String(32), unique=True, nullable=False),
    Column("slug", String(150), unique=True, nullable=False),
    Column("name", String(120), nullable=False),
    Column("category", String(48), ForeignKey("categories.name"), nullable=False),
    Column("variant", String(80), nullable=False, default=""),
    Column("description", Text, nullable=False),
    Column("image", String(500), nullable=False, default=""),
    Column("price", Integer, nullable=False),
    Column("stock", Integer, nullable=False, default=0),
    Column("reserved", Integer, nullable=False, default=0),
    Column("low_threshold", Integer, nullable=False, default=5),
    Column("active", Boolean, nullable=False, default=True),
    CheckConstraint(
        "price > 0 AND reserved >= 0 AND stock >= reserved AND low_threshold >= 0", name="product_counts"
    ),
    Index("ix_products_catalog", "active", "category", "price"),
    Index("ix_products_recent", "active", "created_at"),
)

cart = Table(
    "cart_lines",
    metadata,
    foreign("account_id", "accounts.id", primary_key=True),
    foreign("product_id", "products.id", primary_key=True),
    Column("quantity", Integer, nullable=False),
    CheckConstraint("quantity BETWEEN 1 AND 99", name="cart_quantity"),
)

orders = Table(
    "orders",
    metadata,
    id_column(),
    created(),
    foreign("account_id", "accounts.id"),
    Column("number", String(20), unique=True, nullable=False),
    Column("request_key", String(128), nullable=False),
    Column("fingerprint", String(64), nullable=False),
    Column("status", String(24), nullable=False),
    Column("total", BigInteger().with_variant(Integer(), "sqlite"), nullable=False),
    Column("address", JSON, nullable=False),
    Column("expires_at", DateTime, nullable=False),
    UniqueConstraint("account_id", "request_key"),
    Index("ix_orders_account_date", "account_id", "created_at"),
    Index("ix_orders_status_expiry", "status", "expires_at"),
    Index("ix_orders_date", "created_at"),
)

lines = Table(
    "order_lines",
    metadata,
    foreign("order_id", "orders.id", primary_key=True),
    foreign("product_id", "products.id", primary_key=True, index=True),
    Column("name", String(120), nullable=False),
    Column("image", String(500), nullable=False),
    Column("unit_price", Integer, nullable=False),
    Column("quantity", Integer, nullable=False),
    CheckConstraint("unit_price > 0 AND quantity BETWEEN 1 AND 99", name="order_line_counts"),
)

movements = Table(
    "inventory_movements",
    metadata,
    id_column(),
    created(),
    foreign("product_id", "products.id", index=True),
    Column("order_id", String(32), ForeignKey("orders.id")),
    Column("stock_delta", Integer, nullable=False),
    Column("reserved_delta", Integer, nullable=False),
    Column("reason", String(160), nullable=False),
)

events = Table(
    "order_events",
    metadata,
    id_column(),
    created(),
    foreign("order_id", "orders.id", index=True),
    Column("status", String(24), nullable=False),
    Column("description", String(180), nullable=False),
)

payments = Table(
    "payments",
    metadata,
    id_column(),
    created(),
    foreign("order_id", "orders.id"),
    Column("request_key", String(128), nullable=False),
    Column("scenario", String(20), nullable=False),
    Column("status", String(20), nullable=False),
    Column("amount", BigInteger().with_variant(Integer(), "sqlite"), nullable=False),
    UniqueConstraint("order_id", "request_key"),
    Index("ix_payments_date", "created_at"),
)

shipments = Table(
    "shipments",
    metadata,
    foreign("order_id", "orders.id", primary_key=True),
    Column("tracking", String(24), unique=True, nullable=False),
    Column("status", String(24), nullable=False),
    Column("estimated_at", DateTime, nullable=False),
)

outbox = Table(
    "outbox",
    metadata,
    id_column(),
    created(),
    Column("topic", String(40), nullable=False),
    Column("payload", JSON, nullable=False),
    Column("status", String(16), nullable=False, default="pending"),
    Column("attempts", Integer, nullable=False, default=0),
    Column("lease_token", String(32)),
    Column("available_at", DateTime, nullable=False, default=now),
    Column("error", String(120), nullable=True),
    Index("ix_outbox_delivery", "status", "available_at"),
)

notifications = Table(
    "notifications",
    metadata,
    id_column(),
    created(),
    foreign("outbox_id", "outbox.id", unique=True),
    Column("topic", String(40), nullable=False),
    Column("payload", JSON, nullable=False),
)
