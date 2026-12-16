from redis.exceptions import ConnectionError

from app.catalog import CatalogCache


class TestRedis:
    __test__ = False

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def setex(self, key, _ttl, value):
        self.data[key] = value

    def set(self, key, value):
        self.data[key] = value


def test_catalog_cache_invalidation_and_fallback():
    cache = CatalogCache("", 45)
    cache.redis = TestRedis()
    assert cache.get(("shop",), lambda: {"quantity": 5})["quantity"] == 5
    assert cache.get(("shop",), lambda: {"quantity": 4})["quantity"] == 5
    cache.invalidate()
    assert cache.get(("shop",), lambda: {"quantity": 4})["quantity"] == 4

    def offline(_key):
        raise ConnectionError("cache down")

    cache.redis.get = offline
    assert cache.get(("shop",), lambda: {"quantity": 3})["quantity"] == 3


def test_filtered_catalog_and_addresses(system):
    _, client = system
    raw = client.get("/api/v1/products?category=Tech&min_price=10000&sort=price-desc").json()
    assert raw["total"] == 1 and raw["items"][0]["name"] == "Stillwave Headphones"
    assert client.get("/api/v1/products?stocked=true").json()["total"] == 5
    assert client.get("/api/v1/products?min_price=100&max_price=20").status_code == 422
