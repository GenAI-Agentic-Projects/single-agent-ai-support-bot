import pytest
from fastapi.testclient import TestClient

from app.clients.opentext_client import OpenTextHTTPError
from app.main import app, get_support_service
from app.models.support import SupportResource


class StubSupportService:
    def __init__(self, resources=None, error=None) -> None:
        self.resources = resources or []
        self.error = error

    def search(self, text: str, start: int = 1, max_results: int = 5):
        if self.error:
            raise self.error
        return self.resources


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_successful_search(client: TestClient) -> None:
    app.dependency_overrides[get_support_service] = lambda: StubSupportService(
        resources=[
            SupportResource(
                id="123",
                title="Vertica guide",
                summary="Using Vertica",
                source="OpenText",
                url="https://example.test/vertica",
            )
        ]
    )

    response = client.get("/api/support/search", params={"q": "vertica", "limit": 5})

    assert response.status_code == 200
    assert response.json()[0]["id"] == "123"
    assert response.json()[0]["title"] == "Vertica guide"


@pytest.mark.parametrize("query", ["", "   "])
def test_empty_query_is_rejected(client: TestClient, query: str) -> None:
    response = client.get("/api/support/search", params={"q": query})

    assert response.status_code == 422


def test_missing_query_is_rejected(client: TestClient) -> None:
    response = client.get("/api/support/search")

    assert response.status_code == 422


@pytest.mark.parametrize("limit", [0, 51])
def test_invalid_limit_is_rejected(client: TestClient, limit: int) -> None:
    response = client.get("/api/support/search", params={"q": "vertica", "limit": limit})

    assert response.status_code == 422


def test_no_results_returns_empty_list(client: TestClient) -> None:
    app.dependency_overrides[get_support_service] = lambda: StubSupportService()

    response = client.get("/api/support/search", params={"q": "no-match"})

    assert response.status_code == 200
    assert response.json() == []


def test_upstream_failure_returns_generic_bad_gateway(client: TestClient) -> None:
    app.dependency_overrides[get_support_service] = lambda: StubSupportService(
        error=OpenTextHTTPError(503)
    )

    response = client.get("/api/support/search", params={"q": "vertica"})

    assert response.status_code == 502
    assert response.json() == {"detail": "Upstream support search is unavailable"}
