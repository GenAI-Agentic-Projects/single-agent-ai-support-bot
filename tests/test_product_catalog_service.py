from pathlib import Path

import httpx
import pytest

from app.clients.product_catalog_client import (
    ProductCatalogClient,
    ProductCatalogUnavailableError,
)
from app.config import Settings
from app.services.product_catalog_service import ProductCatalogService


CATALOG_URL = "https://my.opentext.com/support/products/"


class StubCatalogClient:
    def __init__(self, payload=None, error=None) -> None:
        self.payload = payload
        self.error = error

    def fetch_catalog(self):
        if self.error:
            raise self.error
        return self.payload


def test_exact_product_match() -> None:
    service = ProductCatalogService(
        StubCatalogClient(
            {"products": [{"name": "Vertica", "identifier": "vertica"}]}
        )
    )

    products = service.search_products("Vertica")

    assert [product.name for product in products] == ["Vertica"]


def test_partial_product_match() -> None:
    service = ProductCatalogService(
        StubCatalogClient(
            {"items": [{"name": "Analytics Database", "id": "analytics-database"}]}
        )
    )

    products = service.search_products("analytics")

    assert [product.name for product in products] == ["Analytics Database"]


def test_case_insensitive_product_match() -> None:
    service = ProductCatalogService(
        StubCatalogClient({"results": [{"title": "Access Manager (NAM)"}]})
    )

    products = service.search_products("aCcEsS mAnAgEr")

    assert [product.name for product in products] == ["Access Manager (NAM)"]


def test_no_product_match() -> None:
    service = ProductCatalogService(
        StubCatalogClient({"products": [{"name": "Vertica"}]})
    )

    assert service.search_products("unrelated") == []


def test_upstream_catalog_failure() -> None:
    service = ProductCatalogService(
        StubCatalogClient(error=ProductCatalogUnavailableError("unavailable"))
    )

    with pytest.raises(ProductCatalogUnavailableError):
        service.search_products("Vertica")


def test_malformed_records_are_skipped() -> None:
    service = ProductCatalogService(
        StubCatalogClient(
            {
                "products": [
                    {"identifier": "missing-name"},
                    "not-a-record",
                    {"name": "", "identifier": "blank-name"},
                    {"name": "Vertica", "identifier": "vertica"},
                ]
            }
        )
    )

    assert [product.name for product in service.search_products("vertica")] == ["Vertica"]


def test_catalog_client_rejects_missing_source() -> None:
    config = Settings(_env_file=None, opentext_product_catalog_url="")
    client = ProductCatalogClient(config=config)

    with pytest.raises(ProductCatalogUnavailableError, match="No OpenText"):
        client.fetch_catalog()


def test_catalog_client_handles_http_and_timeout() -> None:
    def error_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    timeout_client = httpx.Client(transport=httpx.MockTransport(error_handler))
    config = Settings(
        _env_file=None,
        opentext_product_catalog_url=CATALOG_URL,
    )

    client = ProductCatalogClient(config=config, http_client=timeout_client)

    with pytest.raises(ProductCatalogUnavailableError, match="timed out"):
        client.fetch_catalog()


def test_catalog_client_parses_minimal_html_fixture() -> None:
    fixture = (
        Path(__file__).parent / "fixtures" / "product_catalog.html"
    ).read_text(encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == CATALOG_URL
        return httpx.Response(200, text=fixture, headers={"Content-Type": "text/html"})

    config = Settings(
        _env_file=None,
        opentext_base_url="https://my.opentext.com",
        opentext_product_catalog_url=CATALOG_URL,
    )
    client = ProductCatalogClient(
        config=config,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    records = client.fetch_catalog()

    assert records == [
        {
            "name": "Analytics Database",
            "url": "https://my.opentext.com/support/products/analytics-database",
            "identifier": "analytics-database",
        },
        {
            "name": "Vertica",
            "url": "https://my.opentext.com/support/products/vertica",
            "identifier": "vertica",
        },
    ]


def test_catalog_client_rejects_html_without_parseable_products() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><body><p>Product catalogue unavailable</p></body></html>",
            headers={"Content-Type": "text/html"},
        )

    config = Settings(
        _env_file=None,
        opentext_product_catalog_url=CATALOG_URL,
    )
    client = ProductCatalogClient(
        config=config,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProductCatalogUnavailableError, match="no parseable products"):
        client.fetch_catalog()


def test_catalog_client_handles_relative_urls_duplicates_and_unrelated_links() -> None:
    fixture = (
        Path(__file__).parent / "fixtures" / "product_catalog_robust.html"
    ).read_text(encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=fixture, headers={"Content-Type": "text/html"})

    config = Settings(
        _env_file=None,
        opentext_base_url="https://my.opentext.com",
        opentext_product_catalog_url=CATALOG_URL,
    )
    client = ProductCatalogClient(
        config=config,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    records = client.fetch_catalog()

    assert records == [
        {
            "name": "Analytics Database",
            "url": "https://my.opentext.com/support/products/analytics-database",
            "identifier": "analytics-database",
        },
        {
            "name": "Vertica",
            "url": "https://my.opentext.com/support/products/vertica",
            "identifier": "vertica",
        },
    ]


def test_catalog_client_ignores_minor_unrelated_elements() -> None:
    fixture = (
        "<html><body><header>Navigation</header><div>"
        '<a href="/support/products/vertica"><span>  Vertica  </span></a>'
        "</div><footer>Footer</footer></body></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=fixture)

    config = Settings(
        _env_file=None,
        opentext_base_url="https://my.opentext.com",
        opentext_product_catalog_url=CATALOG_URL,
    )
    client = ProductCatalogClient(
        config=config,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    records = client.fetch_catalog()

    assert records[0]["name"] == "Vertica"


def test_catalog_client_handles_http_503() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="provider unavailable")

    config = Settings(
        _env_file=None,
        opentext_product_catalog_url=CATALOG_URL,
    )
    client = ProductCatalogClient(
        config=config,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(ProductCatalogUnavailableError, match="503"):
        client.fetch_catalog()
