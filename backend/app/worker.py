import time

from celery import Celery
from sqlalchemy.exc import SQLAlchemyError

from .catalog import CatalogCache
from .config import Settings
from .db import Database
from .runtime import DeliveryRuntime, log

config = Settings()
app = Celery("shipscale", broker=config.broker)
app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=3,
    broker_transport_options={"confirm_publish": True},
    task_publish_retry=False,
    accept_content=["json"],
    task_serializer="json",
)
runtime = DeliveryRuntime(Database(config.database), CatalogCache(config.redis_url, config.cache_ttl))


@app.task(
    name="shipscale.deliver",
    autoretry_for=(SQLAlchemyError,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def deliver(event_id, attempt, lease_token=None):
    if lease_token is not None:
        runtime.deliver(event_id, attempt, lease_token)


if __name__ == "__main__":
    if not config.broker:
        raise SystemExit("BROKER_URL is required for the separate outbox relay.")
    while True:
        try:
            runtime.tick(lambda *claim: deliver.apply_async(args=claim))
        except Exception as error:
            log.warning("relay_cycle_failed type=%s", type(error).__name__)
        time.sleep(2)
