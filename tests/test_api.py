import pytest
from fastapi.testclient import TestClient

from app.agent.support_agent import AgentResponse
from app.clients.opentext_client import OpenTextHTTPError
from app.clients.product_catalog_client import ProductCatalogUnavailableError
from app.main import app, get_support_agent, get_support_service, get_product_catalog_service
from app.models.support import SupportResource
from app.models.product import Product


class StubSupportService:
    def __init__(self, resources=None, error=None):
        self.resources = resources or []
        self.error = error

    def search(self, text, start=1, max_results=5):
        if self.error:
            raise self.error
        return self.resources


class StubProductService:
    def __init__(self, products=None, error=None):
        self.products = products or []
        self.error = error

    def search_products(self, query):
        if self.error:
            raise self.error
        return self.products


class StubAgent:
    def __init__(self, response=None, error=None):
        self.response = response or AgentResponse(answer="Approved sources found.", sources=["https://example.test/source"], tools_used=["search_support"])
        self.error = error

    def answer(self, question):
        if self.error:
            raise self.error
        return self.response


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_and_frontend_are_available(client):
    assert client.get("/health").json() == {"status": "healthy"}
    home = client.get("/")
    assert home.status_code == 200
    assert "OpenText Support AI Assistant" in home.text
    assert client.get("/static/app.js").status_code == 200


def test_support_search_success_and_empty(client):
    app.dependency_overrides[get_support_service] = lambda: StubSupportService([
        SupportResource(id="123", title="Vertica guide", source="OpenText", url="https://example.test/guide")
    ])
    success = client.get("/api/support/search", params={"q": "vertica", "limit": 5})
    assert success.status_code == 200
    assert success.json()[0]["id"] == "123"

    app.dependency_overrides[get_support_service] = lambda: StubSupportService()
    empty = client.get("/api/support/search", params={"q": "missing"})
    assert empty.status_code == 200
    assert empty.json() == []


def test_support_search_validation_and_upstream(client):
    assert client.get("/api/support/search", params={"q": "   "}).status_code == 422
    app.dependency_overrides[get_support_service] = lambda: StubSupportService(error=OpenTextHTTPError(503))
    assert client.get("/api/support/search", params={"q": "vertica"}).status_code == 502


def test_product_search_success_and_envelope(client):
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductService([
        Product(name="Vertica Analytics Platform", url="https://my.opentext.com/support/products/vertica", identifier="vertica")
    ])
    response = client.get("/api/products/search", params={"q": "vertica", "limit": 10})
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["query"] == "vertica"


def test_product_search_no_match_and_validation(client):
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductService()
    assert client.get("/api/products/search", params={"q": "missing"}).json()["results"] == []
    assert client.get("/api/products/search", params={"q": "vertica", "limit": 51}).status_code == 422


def test_product_search_upstream_failure(client):
    app.dependency_overrides[get_product_catalog_service] = lambda: StubProductService(error=ProductCatalogUnavailableError("private"))
    response = client.get("/api/products/search", params={"q": "vertica"})
    assert response.status_code == 502
    assert "private" not in response.text


def test_chat_success_and_request_id(client):
    app.dependency_overrides[get_support_agent] = lambda: StubAgent()
    response = client.post("/api/chat", json={"question": "Find Vertica support"}, headers={"X-Request-ID": "test-id"})
    assert response.status_code == 200
    assert response.json()["answer"]
    assert response.headers["X-Request-ID"] == "test-id"


def test_chat_rejects_invalid_question(client):
    assert client.post("/api/chat", json={"question": "   "}).status_code == 422
    assert client.post("/api/chat", json={"question": "x" * 201}).status_code == 422


def test_chat_hides_agent_failure(client):
    app.dependency_overrides[get_support_agent] = lambda: StubAgent(error=RuntimeError("private stack"))
    response = client.post("/api/chat", json={"question": "Vertica support"})
    assert response.status_code == 503
    assert "private" not in response.text
