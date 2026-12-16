import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .admin_api import router as admin_api
from .api import router as customer_api
from .auth import AuthService
from .catalog import CatalogCache
from .config import Settings
from .db import Database
from .errors import DomainError
from .middleware import add_http_middleware, error_response, log
from .runtime import DeliveryRuntime

outbox_gauge = Gauge("shipscale_outbox_events", "Outbox events by delivery status", ["status"])


def create_app(settings=None, start_local_worker=True):
    settings = settings or Settings()
    db = Database(settings.database)
    cache = CatalogCache(settings.redis_url, settings.cache_ttl)
    runtime = DeliveryRuntime(db, cache)

    async def run_local(stop):
        while not stop.is_set():
            try:
                await asyncio.to_thread(runtime.tick)
            except Exception as error:
                log.warning("local_cycle_failed type=%s", type(error).__name__)
            try:
                await asyncio.wait_for(stop.wait(), timeout=2)
            except TimeoutError:
                pass

    @asynccontextmanager
    async def lifespan(_app):
        if len(settings.secret.encode()) < 32:
            raise RuntimeError("Set JWT_SECRET to at least 32 random bytes.")
        stop = asyncio.Event()
        task = asyncio.create_task(run_local(stop)) if start_local_worker and not settings.broker else None
        try:
            yield
        finally:
            stop.set()
            if task:
                await task
            db.engine.dispose()

    app = FastAPI(title="ShipScale API", version="1.0.0", lifespan=lifespan)
    app.state.db = db
    app.state.cache = cache
    app.state.auth = AuthService(settings.secret)
    app.state.settings = settings
    app.state.runtime = runtime
    add_http_middleware(app, settings, cache)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
    )

    @app.exception_handler(DomainError)
    async def domain_error(request, error):
        return error_response(request, error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        details = [".".join(map(str, item["loc"][1:])) + " " + item["msg"] for item in error.errors()]
        return error_response(request, 422, "validation_error", " ".join(details))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, error):
        return error_response(
            request, error.status_code, "http_error", str(error.detail), **(error.headers or {})
        )

    @app.exception_handler(OperationalError)
    async def database_error(request, _error):
        return error_response(request, 503, "database_unavailable", "Database is temporarily unavailable.")

    @app.get("/health/live", tags=["operations"])
    def live():
        return {"status": "alive"}

    @app.get("/health/ready", tags=["operations"])
    def ready():
        with db.engine.connect() as conn:
            conn.execute(text("SELECT id FROM products LIMIT 1"))
        return {"status": "ready"}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        if not settings.metrics:
            raise HTTPException(404, "Metrics disabled")
        with db.engine.connect() as conn:
            counts = runtime.counts(conn)
        for status in ("pending", "leased", "failed", "done"):
            outbox_gauge.labels(status).set(counts.get(status, 0))
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    app.include_router(customer_api)
    app.include_router(admin_api)
    return app


app = create_app()
