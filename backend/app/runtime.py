import logging
from datetime import timedelta

from celery.exceptions import OperationalError
from sqlalchemy import func, insert, select, update

from .db import new_id, now
from .models import notifications, outbox
from .orders import expire_orders

log = logging.getLogger("shipscale")
MAX_ATTEMPTS = 5


class DeliveryRuntime:
    def __init__(self, database, cache):
        self.database = database
        self.cache = cache

    def claim(self):
        with self.database.write() as conn:
            event = (
                conn.execute(
                    select(outbox)
                    .where(outbox.c.status.in_(["pending", "leased"]), outbox.c.available_at <= now())
                    .order_by(outbox.c.available_at, outbox.c.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                .mappings()
                .first()
            )
            if not event:
                return None
            if event["attempts"] >= MAX_ATTEMPTS:
                conn.execute(
                    update(outbox)
                    .where(outbox.c.id == event["id"])
                    .values(status="failed", lease_token=None, error=event["error"] or "DeliveryLeaseExpired")
                )
                return None
            attempt = event["attempts"] + 1
            lease_token = new_id()
            conn.execute(
                update(outbox)
                .where(outbox.c.id == event["id"])
                .values(
                    attempts=attempt,
                    lease_token=lease_token,
                    status="leased",
                    available_at=now() + timedelta(seconds=120),
                )
            )
            return event["id"], attempt, lease_token

    def failed(self, event_id, attempt, lease_token, error):
        with self.database.write() as conn:
            conn.execute(
                update(outbox)
                .where(
                    outbox.c.id == event_id,
                    outbox.c.attempts == attempt,
                    outbox.c.lease_token == lease_token,
                    outbox.c.status == "leased",
                )
                .values(
                    error=type(error).__name__,
                    lease_token=None,
                    status="failed" if attempt >= MAX_ATTEMPTS else "pending",
                    available_at=now() + timedelta(seconds=min(2**attempt, 60)),
                )
            )

    def deliver(self, event_id, attempt, lease_token):
        with self.database.write() as conn:
            event = (
                conn.execute(select(outbox).where(outbox.c.id == event_id).with_for_update())
                .mappings()
                .first()
            )
            if (
                not event
                or event["status"] != "leased"
                or event["attempts"] != attempt
                or event["lease_token"] != lease_token
            ):
                return
            prior = conn.scalar(select(notifications.c.id).where(notifications.c.outbox_id == event_id))
            if not prior:
                conn.execute(
                    insert(notifications).values(
                        outbox_id=event_id, topic=event["topic"], payload=event["payload"]
                    )
                )
            conn.execute(
                update(outbox)
                .where(outbox.c.id == event_id)
                .values(status="done", lease_token=None, error=None)
            )

    def tick(self, publish=None):
        for _ in range(20):
            with self.database.write() as conn:
                expired = expire_orders(conn)
            if not expired:
                break
            self.cache.invalidate()
        for _ in range(30):
            claim = self.claim()
            if not claim:
                break
            try:
                (publish or self.deliver)(*claim)
            except Exception as error:
                self.failed(*claim, error)
                log.warning("delivery_retry type=%s", type(error).__name__)
                if isinstance(error, OperationalError):
                    break

    def counts(self, conn):
        return dict(conn.execute(select(outbox.c.status, func.count()).group_by(outbox.c.status)).all())
