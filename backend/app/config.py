import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./shipscale.sqlite"))
    secret: str = field(default_factory=lambda: os.getenv("JWT_SECRET", ""))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", ""))
    broker: str = field(default_factory=lambda: os.getenv("BROKER_URL", ""))
    origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        )
    )
    secure_cookies: bool = field(default_factory=lambda: os.getenv("SECURE_COOKIES") == "true")
    cache_ttl: int = field(default_factory=lambda: int(os.getenv("CATALOG_CACHE_TTL", "45")))
    reservation_minutes: int = field(default_factory=lambda: int(os.getenv("RESERVATION_MINUTES", "15")))
    login_limit: int = field(default_factory=lambda: int(os.getenv("LOGIN_LIMIT_PER_MINUTE", "20")))
    api_limit: int = field(default_factory=lambda: int(os.getenv("API_LIMIT_PER_MINUTE", "600")))
    metrics: bool = field(default_factory=lambda: os.getenv("ENABLE_METRICS", "true") == "true")
