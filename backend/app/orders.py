import hashlib
import json
from datetime import timedelta

from sqlalchemy import delete, insert, select, update

from .catalog import availability
from .db import new_id, now
from .errors import conflict, missing
from .models import accounts, cart, events, lines, movements, orders, outbox, payments, products, shipments

TRANSITIONS = {
    "payment_pending": {"paid", "failed", "cancelled"},
    "paid": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "failed": set(),
    "cancelled": set(),
}
DESCRIPTIONS = {
    "payment_pending": "Order placed and inventory reserved.",
    "paid": "Simulated payment approved.",
    "processing": "Order is being packed.",
    "shipped": "Shipment handed to the simulated carrier.",
    "delivered": "Shipment marked delivered.",
    "cancelled": "Order cancelled.",
    "failed": "Simulated payment declined.",
}
ORDER_FIELDS = ("id", "number", "status", "total", "address", "created_at", "expires_at", "account_id")
PAYMENT_FIELDS = ("id", "order_id", "label", "status", "amount", "created_at")


def enqueue(conn, topic, **payload):
    conn.execute(insert(outbox).values(topic=topic, payload=payload))


def record(conn, product_id, stock_delta, reserved_delta, reason, order_id=None):
    conn.execute(
        insert(movements).values(
            product_id=product_id,
            stock_delta=stock_delta,
            reserved_delta=reserved_delta,
            reason=reason,
            order_id=order_id,
        )
    )


def low_stock(conn, product_id, before, after, threshold):
    if before > threshold >= after:
        enqueue(conn, "inventory.low_stock", product_id=product_id, available=after)


def set_stock(conn, product_id, delta, reason):
    if not delta:
        raise conflict("Enter a nonzero stock adjustment.")
    row = (
        conn.execute(
            update(products)
            .where(
                products.c.id == product_id,
                products.c.stock + delta >= products.c.reserved,
                products.c.stock + delta <= 1_000_000,
            )
            .values(stock=products.c.stock + delta)
            .returning(products)
        )
        .mappings()
        .first()
    )
    if not row:
        if not conn.scalar(select(products.c.id).where(products.c.id == product_id)):
            raise missing("Product")
        raise conflict("Adjustment would use reserved units or exceed the stock limit.")
    record(conn, product_id, delta, 0, reason)
    available = row["stock"] - row["reserved"]
    low_stock(conn, product_id, available - delta, available, row["low_threshold"])
    return dict(row)


def lock_account(conn, account_id):
    conn.execute(select(accounts.c.id).where(accounts.c.id == account_id).with_for_update()).one()


def cart_rows(conn, account_id):
    return (
        conn.execute(
            select(products, cart.c.quantity)
            .join(cart, cart.c.product_id == products.c.id)
            .where(cart.c.account_id == account_id)
            .order_by(products.c.id)
        )
        .mappings()
        .all()
    )


def cart_view(conn, account_id):
    items = [
        {
            "product_id": row["id"],
            "slug": row["slug"],
            "name": row["name"],
            "image": row["image"],
            "price": row["price"],
            "quantity": row["quantity"],
            "active": row["active"],
            "available": row["stock"] - row["reserved"],
        }
        for row in cart_rows(conn, account_id)
    ]
    return {"items": items, "total": sum(item["price"] * item["quantity"] for item in items)}


def set_cart(conn, account_id, product_id, quantity):
    lock_account(conn, account_id)
    match = (cart.c.account_id == account_id, cart.c.product_id == product_id)
    if quantity == 0:
        conn.execute(delete(cart).where(*match))
        return cart_view(conn, account_id)
    product = (
        conn.execute(select(products).where(products.c.id == product_id, products.c.active))
        .mappings()
        .first()
    )
    if not product:
        raise missing("Product")
    if quantity > product["stock"] - product["reserved"]:
        raise conflict(
            f"Only {product['stock'] - product['reserved']} units of {product['name']} are available."
        )
    if not conn.execute(update(cart).where(*match).values(quantity=quantity)).rowcount:
        count = len(cart_rows(conn, account_id))
        if count >= 40:
            raise conflict("A cart can contain up to 40 distinct products.")
        conn.execute(insert(cart).values(account_id=account_id, product_id=product_id, quantity=quantity))
    return cart_view(conn, account_id)


def order_view(conn, rows):
    ids = [row["id"] for row in rows]
    if not ids:
        return []
    items = {order_id: [] for order_id in ids}
    timeline = {order_id: [] for order_id in ids}
    for item in conn.execute(
        select(lines).where(lines.c.order_id.in_(ids)).order_by(lines.c.product_id)
    ).mappings():
        items[item["order_id"]].append(dict(item))
    for event in conn.execute(
        select(events).where(events.c.order_id.in_(ids)).order_by(events.c.created_at, events.c.id)
    ).mappings():
        timeline[event["order_id"]].append(dict(event))
    shipping = {
        item["order_id"]: dict(item)
        for item in conn.execute(select(shipments).where(shipments.c.order_id.in_(ids))).mappings()
    }
    return [
        {
            **{key: row[key] for key in ORDER_FIELDS},
            **({"customer": row["customer"]} if "customer" in row else {}),
            "items": items[row["id"]],
            "history": timeline[row["id"]],
            "shipment": shipping.get(row["id"]),
        }
        for row in rows
    ]


def get_order(conn, order_id, account_id=None, lock=False):
    query = select(orders).where(orders.c.id == order_id)
    if account_id is not None:
        query = query.where(orders.c.account_id == account_id)
    row = conn.execute(query.with_for_update() if lock else query).mappings().first()
    if row is None:
        raise missing("Order")
    return row


def record_status(conn, order_id, status, description=None):
    conn.execute(
        insert(events).values(
            order_id=order_id, status=status, description=description or DESCRIPTIONS[status]
        )
    )
    enqueue(conn, f"order.{status}", order_id=order_id)


def checkout(conn, account_id, key, address, hold_minutes):
    lock_account(conn, account_id)
    fingerprint = hashlib.sha256(json.dumps(address, sort_keys=True).encode()).hexdigest()
    prior = (
        conn.execute(select(orders).where(orders.c.account_id == account_id, orders.c.request_key == key))
        .mappings()
        .first()
    )
    if prior:
        if prior["fingerprint"] != fingerprint:
            raise conflict("This checkout key was already used with a different address.")
        return order_view(conn, [prior])[0]
    items = cart_rows(conn, account_id)
    if not items:
        raise conflict("Your bag is empty.")
    order_id = new_id()
    held = []
    for item in items:
        quantity = item["quantity"]
        row = (
            conn.execute(
                update(products)
                .where(products.c.id == item["id"], products.c.active, availability >= quantity)
                .values(reserved=products.c.reserved + quantity)
                .returning(products)
            )
            .mappings()
            .first()
        )
        if row is None:
            raise conflict(f"{item['name']} is no longer available in that quantity.")
        left = row["stock"] - row["reserved"]
        low_stock(conn, row["id"], left + quantity, left, row["low_threshold"])
        held.append(
            {
                "order_id": order_id,
                "product_id": row["id"],
                "name": row["name"],
                "image": row["image"],
                "unit_price": row["price"],
                "quantity": quantity,
            }
        )
    total = sum(item["unit_price"] * item["quantity"] for item in held)
    order = (
        conn.execute(
            insert(orders)
            .values(
                id=order_id,
                account_id=account_id,
                number=f"SS-{order_id[:12].upper()}",
                request_key=key,
                fingerprint=fingerprint,
                status="payment_pending",
                total=total,
                address=address,
                expires_at=now() + timedelta(minutes=hold_minutes),
            )
            .returning(orders)
        )
        .mappings()
        .one()
    )
    conn.execute(insert(lines), held)
    for item in held:
        record(conn, item["product_id"], 0, item["quantity"], "Order reservation", order_id)
    conn.execute(delete(cart).where(cart.c.account_id == account_id))
    record_status(conn, order_id, "payment_pending")
    return order_view(conn, [order])[0]


def move_order_stock(conn, order_id, mode):
    for line in conn.execute(
        select(lines).where(lines.c.order_id == order_id).order_by(lines.c.product_id)
    ).mappings():
        quantity = line["quantity"]
        stock_delta = {"release": 0, "consume": -quantity, "restore": quantity}[mode]
        reserved_delta = 0 if mode == "restore" else -quantity
        conn.execute(
            update(products)
            .where(products.c.id == line["product_id"])
            .values(stock=products.c.stock + stock_delta, reserved=products.c.reserved + reserved_delta)
        )
        record(conn, line["product_id"], stock_delta, reserved_delta, mode.capitalize(), order_id)


def change_status(conn, order, status, description=None):
    if status not in TRANSITIONS[order["status"]]:
        raise conflict(f"Cannot move an order from {order['status'].replace('_', ' ')} to {status}.")
    order_id = order["id"]
    if order["status"] == "payment_pending" and status in {"paid", "failed", "cancelled"}:
        move_order_stock(conn, order_id, "consume" if status == "paid" else "release")
        if status != "paid":
            conn.execute(
                update(payments)
                .where(payments.c.order_id == order_id, payments.c.status.in_(["pending", "timeout"]))
                .values(status="expired")
            )
    if status == "cancelled" and order["status"] in {"paid", "processing"}:
        move_order_stock(conn, order_id, "restore")
        conn.execute(
            insert(payments).values(
                order_id=order_id,
                request_key=f"refund:{order_id}",
                scenario="refund",
                status="refunded",
                amount=-order["total"],
            )
        )
    if status == "shipped":
        conn.execute(
            insert(shipments).values(
                order_id=order_id,
                tracking=f"SG-{new_id()[:12].upper()}",
                status=status,
                estimated_at=now() + timedelta(days=3),
            )
        )
    if status == "delivered":
        conn.execute(update(shipments).where(shipments.c.order_id == order_id).values(status=status))
    record_status(conn, order_id, status, description)
    return (
        conn.execute(update(orders).where(orders.c.id == order_id).values(status=status).returning(orders))
        .mappings()
        .one()
    )


def payment_view(row):
    return {
        **{key: row[key] for key in ("id", "order_id", "status", "amount", "created_at")},
        "label": "Simulated refund" if row["scenario"] == "refund" else "Simulated payment",
    }


def pay(conn, order_id, account_id, key, scenario):
    if key.startswith("refund:"):
        raise conflict("Use a different payment request key.")
    order = get_order(conn, order_id, account_id, lock=True)
    prior = (
        conn.execute(select(payments).where(payments.c.order_id == order_id, payments.c.request_key == key))
        .mappings()
        .first()
    )
    if prior:
        if prior["scenario"] != scenario:
            raise conflict("This payment key was already used with a different scenario.")
        return {"payment": payment_view(prior), "order": order_view(conn, [order])[0]}
    if order["status"] != "payment_pending":
        raise conflict("This order is no longer awaiting payment.")
    if order["expires_at"] <= now():
        expired = change_status(conn, order, "cancelled", "Inventory reservation expired.")
        return {"payment": None, "order": order_view(conn, [expired])[0]}
    conn.execute(
        update(payments)
        .where(payments.c.order_id == order_id, payments.c.status.in_(["pending", "timeout"]))
        .values(status="superseded")
    )
    state = {"approve": "succeeded", "decline": "failed", "pending": "pending", "timeout": "timeout"}[
        scenario
    ]
    payment = (
        conn.execute(
            insert(payments)
            .values(
                order_id=order_id, request_key=key, scenario=scenario, status=state, amount=order["total"]
            )
            .returning(payments)
        )
        .mappings()
        .one()
    )
    if scenario in {"approve", "decline"}:
        order = change_status(conn, order, "paid" if scenario == "approve" else "failed")
    return {"payment": payment_view(payment), "order": order_view(conn, [order])[0]}


def expire_orders(conn):
    batch = (
        conn.execute(
            select(orders)
            .where(orders.c.status == "payment_pending", orders.c.expires_at <= now())
            .order_by(orders.c.expires_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        .mappings()
        .all()
    )
    for order in batch:
        change_status(conn, order, "cancelled", "Inventory reservation expired.")
    return len(batch)
