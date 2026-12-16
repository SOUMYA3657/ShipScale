from locust import HttpUser, between, task


class CatalogBrowser(HttpUser):
    wait_time = between(0.08, 0.25)

    @task(4)
    def browse(self):
        self.client.get("/api/v1/products?limit=12", name="Catalog")

    @task(2)
    def filter_catalog(self):
        self.client.get("/api/v1/products?category=Tech&stocked=true", name="Filtered catalog")

    @task(1)
    def details(self):
        self.client.get("/api/v1/products/transit-pack-ss-001", name="Product details")
