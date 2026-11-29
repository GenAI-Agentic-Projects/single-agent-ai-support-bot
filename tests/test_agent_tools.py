import pytest

from app.clients.opentext_client import OpenTextHTTPError
from app.clients.product_catalog_client import ProductCatalogUnavailableError
from app.models.product import Product
from app.models.support import SupportResource
from app.tools.agent_tools import (
    AgentTools,
    AgentToolUpstreamError,
    AgentToolValidationError,
)


class StubProductService:
    def __init__(self, products=None, error=None) -> None:
        self.products = products or []
        self.error = error

    def search_products(self, query: str):
        if self.error:
            raise self.error
        return self.products


class StubSupportService:
    def __init__(self, resources=None, error=None) -> None:
        self.resources = resources or []
        self.error = error
        self.calls = []

    def search(self, text: str, start: int = 1, max_results: int = 5):
        self.calls.append({"text": text, "start": start, "max_results": max_results})
        if self.error:
            raise self.error
        return self.resources


def make_tools(product_service=None, support_service=None) -> AgentTools:
    return AgentTools(
        product_service or StubProductService(),
        support_service or StubSupportService(),
    )


def test_search_products_valid_call() -> None:
    tools = make_tools(
        StubProductService(
            [Product(name="Vertica", url="https://my.opentext.com/support/products/vertica", identifier="vertica")]
        )
    )

    result = tools.search_products("  vertica  ")

    assert result == [
        {
            "name": "Vertica",
            "url": "https://my.opentext.com/support/products/vertica",
            "identifier": "vertica",
        }
    ]


def test_search_support_valid_call() -> None:
    support = StubSupportService(
        [SupportResource(id="123", title="Vertica guide", source="OpenText")]
    )
    tools = make_tools(support_service=support)

    result = tools.search_support("vertica", limit=5)

    assert result[0]["id"] == "123"
    assert support.calls == [{"text": "vertica", "start": 1, "max_results": 5}]


@pytest.mark.parametrize("query", ["", "   ", "x" * 201])
def test_search_products_rejects_invalid_query(query: str) -> None:
    tools = make_tools()

    with pytest.raises(AgentToolValidationError):
        tools.search_products(query)


@pytest.mark.parametrize("limit", [0, 51])
def test_search_support_rejects_invalid_limit(limit: int) -> None:
    tools = make_tools()

    with pytest.raises(AgentToolValidationError):
        tools.search_support("vertica", limit=limit)


@pytest.mark.parametrize("query", ["", "   ", "x" * 201])
def test_search_support_rejects_invalid_query(query: str) -> None:
    tools = make_tools()

    with pytest.raises(AgentToolValidationError):
        tools.search_support(query)


def test_search_products_empty_result() -> None:
    tools = make_tools(StubProductService())

    assert tools.search_products("missing") == []


def test_search_support_empty_result() -> None:
    tools = make_tools(support_service=StubSupportService())

    assert tools.search_support("missing") == []


def test_search_products_upstream_failure() -> None:
    tools = make_tools(
        StubProductService(error=ProductCatalogUnavailableError("private detail"))
    )

    with pytest.raises(AgentToolUpstreamError, match="product catalogue"):
        tools.search_products("vertica")


def test_search_support_upstream_failure() -> None:
    tools = make_tools(
        support_service=StubSupportService(error=OpenTextHTTPError(503))
    )

    with pytest.raises(AgentToolUpstreamError, match="support search"):
        tools.search_support("vertica")
