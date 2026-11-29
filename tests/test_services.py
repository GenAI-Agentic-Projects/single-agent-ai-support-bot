from pathlib import Path

import httpx

from app.clients.opentext_client import OpenTextClient
from app.clients.product_catalog_client import ProductCatalogClient
from app.config import Settings
from app.services.product_catalog_service import ProductCatalogService
from app.services.support_service import SupportService


CATALOG_URL = "https://my.opentext.com/support/products/"


def test_product_catalog_html_parsing_and_deduplication():
    fixture = (Path(__file__).parent / "fixtures" / "product_catalog_robust.html").read_text(encoding="utf-8")

    def handler(request: httpx.Request):
        return httpx.Response(200, text=fixture)

    client = ProductCatalogClient(
        config=Settings(_env_file=None, opentext_base_url="https://my.opentext.com", opentext_product_catalog_url=CATALOG_URL),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    records = client.fetch_catalog()
    assert [record["name"] for record in records] == ["Analytics Database", "Vertica"]


def test_opentext_support_client_returns_raw_mocked_response():
    def handler(request: httpx.Request):
        return httpx.Response(200, json={"autnresponse": {"response": {"$": "SUCCESS"}}})

    config = Settings(_env_file=None, opentext_search_url="https://idol-pro.itcs.softwaregrp.com/dah/")
    client = OpenTextClient(config=config, http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    payload = client.search("vertica")
    assert payload["autnresponse"]["response"]["$"] == "SUCCESS"


def test_support_service_normalizes_idol_results_and_skips_malformed():
    class StubClient:
        def search(self, text, start=1, max_results=5):
            return {"autnresponse": {"responsedata": {"autn:hit": [
                {"autn:id": {"$": "123"}, "autn:title": {"$": "Vertica guide"}, "autn:reference": {"$": "https://example.test/guide"}},
                {"autn:id": {"$": ""}},
            ]}}}

    resources = SupportService(StubClient()).search("vertica")
    assert len(resources) == 1
    assert resources[0].title == "Vertica guide"
    assert resources[0].url == "https://example.test/guide"


def test_product_service_normalizes_and_matches_case_insensitively():
    class StubClient:
        def fetch_catalog(self):
            return [{"name": "Analytics Database", "url": "https://my.opentext.com/support/products/analytics-database", "identifier": "analytics-database"}]

    products = ProductCatalogService(StubClient()).search_products("ANALYTICS")
    assert [product.name for product in products] == ["Analytics Database"]
