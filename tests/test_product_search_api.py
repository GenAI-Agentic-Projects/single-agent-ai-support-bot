import pytest
from fastapi.testclient import TestClient

from app.clients.product_catalog_client import ProductCatalogUnavailableError
from app.main import app, get_product_catalog_service
from app.models.product import Product


class StubProductCatalogService:
    def __init__(self, products=None, error=None) -> None:
        self.products = products or []
        self.error = error

    def search_products(self, query: str):
        if self.error:
            raise self.error
        return self.products


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_exact_product_search(client: TestClient) -> None:
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductCatalogService(
        products=[
            Product(
                name="Vertica Analytics Platform",
                url="https://my.opentext.com/support/products/vertica",
                identifier="vertica",
            )
        ]
    )

    response = client.get("/api/products/search", params={"q": "vertica", "limit": 10})

    assert response.status_code == 200
    assert response.json() == {
        "query": "vertica",
        "count": 1,
        "results": [
            {
                "name": "Vertica Analytics Platform",
                "url": "https://my.opentext.com/support/products/vertica",
                "identifier": "vertica",
            }
        ],
    }


def test_partial_product_search(client: TestClient) -> None:
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductCatalogService(
        products=[Product(name="Analytics Database", identifier="analytics-database")]
    )

    response = client.get("/api/products/search", params={"q": "analytics"})

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["results"][0]["name"] == "Analytics Database"


def test_case_insensitive_product_search(client: TestClient) -> None:
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductCatalogService(
        products=[Product(name="Access Manager (NAM)", identifier="netiq-access-manager")]
    )

    response = client.get("/api/products/search", params={"q": "ACCESS manager"})

    assert response.status_code == 200
    assert response.json()["count"] == 1


@pytest.mark.parametrize("query", ["", "   "])
def test_empty_product_query_is_rejected(client: TestClient, query: str) -> None:
    response = client.get("/api/products/search", params={"q": query})

    assert response.status_code == 422


def test_missing_product_query_is_rejected(client: TestClient) -> None:
    response = client.get("/api/products/search")

    assert response.status_code == 422


@pytest.mark.parametrize("limit", [0, 51])
def test_invalid_limit_is_rejected(client: TestClient, limit: int) -> None:
    response = client.get("/api/products/search", params={"q": "vertica", "limit": limit})

    assert response.status_code == 422


def test_no_product_match_returns_empty_list(client: TestClient) -> None:
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductCatalogService()

    response = client.get("/api/products/search", params={"q": "nonexistent-product"})

    assert response.status_code == 200
    assert response.json() == {
        "query": "nonexistent-product",
        "count": 0,
        "results": [],
    }


def test_upstream_catalogue_failure_is_generic(client: TestClient) -> None:
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductCatalogService(
        error=ProductCatalogUnavailableError("private upstream detail")
    )

    response = client.get("/api/products/search", params={"q": "vertica"})

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Upstream product catalogue is unavailable"
    }
