import argparse
from datetime import timedelta
from getpass import getpass

from sqlalchemy import select, update

from .auth import add_account
from .catalog import save_product
from .config import Settings
from .db import Database, now
from .models import accounts, events, orders, payments, products, shipments
from .orders import change_status, checkout, get_order, pay, set_cart, set_stock

CATALOG = [
    (
        "SS-001",
        "Transit Pack",
        "Carry",
        "Graphite / 20 L",
        "backpack",
        8900,
        34,
        "A streamlined commuter pack with weather-resistant nylon, a suspended laptop sleeve, and quick-access pockets.",
    ),
    (
        "SS-002",
        "Stillwave Headphones",
        "Tech",
        "Onyx / Wireless",
        "headphones",
        12900,
        24,
        "Wireless over-ear headphones with soft memory foam cushions, intuitive controls, and an understated finish.",
    ),
    (
        "SS-003",
        "Field Bottle",
        "Drinkware",
        "Sand / 600 mL",
        "bottle",
        3200,
        4,
        "Double-wall stainless steel with a tactile ribbed finish and a leak-resistant cap. Sized for a day in motion.",
    ),
    (
        "SS-004",
        "Shift Mechanical Keyboard",
        "Tech",
        "Slate / 65%",
        "keyboard",
        9900,
        15,
        "A compact 65% mechanical keyboard with a quiet tactile feel and a weighted low-profile body.",
    ),
    (
        "SS-005",
        "Rove Sling",
        "Carry",
        "Olive / 2 L",
        "sling",
        4900,
        7,
        "Ripstop construction, an adjustable strap, and two easy-access compartments for travel essentials.",
    ),
    (
        "SS-006",
        "Daybreak Travel Mug",
        "Drinkware",
        "Oat / 350 mL",
        "mug",
        2700,
        0,
        "A speckled ceramic travel cup with a comfortable tapered grip and a removable spill-resistant lid.",
    ),
]
DEMO_ADDRESS = {
    "name": "Demo Customer",
    "street": "42 Sample Avenue",
    "city": "Portland",
    "region": "Oregon",
    "postal": "97201",
    "country": "United States",
}


def seed_catalog(conn):
    ids = []
    for sku, name, category, variant, image, price, stock, description in CATALOG:
        existing = conn.scalar(select(products.c.id).where(products.c.sku == sku))
        if existing:
            ids.append(existing)
            continue
        product = save_product(
            conn,
            {
                "sku": sku,
                "name": name,
                "category": category,
                "variant": variant,
                "image": f"/images/{image}.webp",
                "price": price,
                "description": description,
            },
        )
        if stock:
            set_stock(conn, product["id"], stock, "Initial demo inventory")
        ids.append(product["id"])
    return ids


def seed_history(conn, ids):
    if conn.scalar(select(accounts.c.id).where(accounts.c.email == "ava@example.com")):
        return
    import secrets

    users = [
        add_account(conn, email, name, secrets.token_urlsafe(30))
        for email, name in [
            ("ava@example.com", "Ava Reed"),
            ("kai@example.com", "Kai Morgan"),
            ("leo@example.com", "Leo Patel"),
            ("mia@example.com", "Mia Chen"),
        ]
    ]
    for index, (days_ago, product, quantity, final) in enumerate(
        [
            (6, 0, 1, "delivered"),
            (5, 1, 2, "delivered"),
            (4, 3, 1, "shipped"),
            (3, 4, 1, "delivered"),
            (2, 0, 2, "processing"),
            (2, 1, 1, "failed"),
            (1, 3, 2, "shipped"),
            (0, 1, 1, "paid"),
            (0, 0, 1, "payment_pending"),
        ]
    ):
        user = users[index % len(users)]
        set_cart(conn, user["id"], ids[product], quantity)
        created = checkout(
            conn, user["id"], f"seed-order-{index}", {**DEMO_ADDRESS, "name": user["name"]}, 15
        )
        order_id = created["id"]
        if final != "payment_pending":
            pay(
                conn,
                order_id,
                user["id"],
                f"seed-payment-{index}",
                "decline" if final == "failed" else "approve",
            )
        for step in ["processing", "shipped", "delivered"][
            : {"processing": 1, "shipped": 2, "delivered": 3}.get(final, 0)
        ]:
            change_status(conn, get_order(conn, order_id, lock=True), step)
        timestamp = now() - timedelta(days=days_ago)
        conn.execute(update(orders).where(orders.c.id == order_id).values(created_at=timestamp))
        conn.execute(update(payments).where(payments.c.order_id == order_id).values(created_at=timestamp))
        event_ids = conn.scalars(
            select(events.c.id).where(events.c.order_id == order_id).order_by(events.c.created_at)
        )
        for sequence, event_id in enumerate(event_ids):
            conn.execute(
                update(events)
                .where(events.c.id == event_id)
                .values(created_at=timestamp + timedelta(seconds=sequence))
            )
        conn.execute(
            update(shipments)
            .where(shipments.c.order_id == order_id)
            .values(estimated_at=timestamp + timedelta(days=3))
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true", help="Add fictional customers and orders.")
    parser.add_argument("--admin", metavar="EMAIL", help="Create an administrator with a prompted password.")
    parser.add_argument("--admin-only", action="store_true", help="Skip inserting demo products.")
    args = parser.parse_args()
    password = None
    if args.admin:
        from email_validator import validate_email

        args.admin = validate_email(args.admin, check_deliverability=False).normalized
        import os

        password = os.getenv("SHIP_ADMIN_PASSWORD") or getpass("Administrator password: ")
        if not 12 <= len(password) <= 128:
            parser.error("Administrator password must be between 12 and 128 characters.")
    with Database(Settings().database).write() as conn:
        if not args.admin_only:
            ids = seed_catalog(conn)
            if args.history:
                seed_history(conn, ids)
        if args.admin:
            add_account(conn, args.admin, "ShipScale Operator", password, role="admin")


if __name__ == "__main__":
    main()
