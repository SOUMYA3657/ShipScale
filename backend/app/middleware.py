import json
import logging
import time
from collections import OrderedDict
from threading import Lock
from uuid import uuid4

from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool

log = logging.getLogger("shipscale.http")
HTTP_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})
requests = Counter("shipscale_http_requests_total", "HTTP responses by route", ["method", "route", "status"])
latency = Histogram("shipscale_http_request_seconds", "HTTP request latency", ["method", "route"])
RATE_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], 65) end
return count
"""


class Limiter:
    def __init__(self, cache):
        self.cache = cache
        self.recent = OrderedDict()
        self.lock = Lock()

    def hits(self, identity):
        key = f"shipscale:rate:{int(time.time() // 60)}:{identity}"
        if self.cache.redis:
            try:
                return self.cache.redis.eval(RATE_SCRIPT, 1, key)
            except RedisError:
                pass
        with self.lock:
            count = self.recent.pop(key, 0) + 1
            self.recent[key] = count
            if len(self.recent) > 10000:
                self.recent.popitem(last=False)
            return count


def error_response(request, status, code, message, **headers):
    return JSONResponse(
        {"error": {"code": code, "message": message, "request_id": request.state.request_id}},
        status_code=status,
        headers=headers,
    )


def add_http_middleware(app, settings, cache):
    limiter = Limiter(cache)
    auth_paths = {f"/api/v1/auth/{route}" for route in ("login", "register", "refresh")}

    @app.middleware("http")
    async def observe(request, call_next):
        request.state.request_id = uuid4().hex
        start = time.monotonic()
        path = request.url.path
        bucket = "auth" if path in auth_paths else "api"
        limit = settings.login_limit if bucket == "auth" else settings.api_limit
        try:
            if path.startswith("/api/") and limit > 0:
                identity = request.client.host if request.client else "unknown"
                hits = await run_in_threadpool(limiter.hits, f"{bucket}:{identity}")
                if hits > limit:
                    response = error_response(
                        request, 429, "rate_limited", "Please try again shortly.", **{"Retry-After": "60"}
                    )
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
        except Exception as error:
            log.error(
                json.dumps(
                    {
                        "event": "request_failed",
                        "request_id": request.state.request_id,
                        "type": type(error).__name__,
                    }
                )
            )
            response = error_response(request, 500, "internal_error", "The request could not be completed.")
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if path not in {"/metrics", "/health/live", "/health/ready"}:
            route = getattr(request.scope.get("route"), "path", "unmatched")
            elapsed = time.monotonic() - start
            method = request.method if request.method in HTTP_METHODS else "OTHER"
            requests.labels(method, route, response.status_code).inc()
            latency.labels(method, route).observe(elapsed)
            log.info(
                json.dumps(
                    {
                        "event": "request",
                        "request_id": request.state.request_id,
                        "method": method,
                        "route": route,
                        "status": response.status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                )
            )
        return response
