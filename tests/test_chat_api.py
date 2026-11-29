import pytest
from fastapi.testclient import TestClient

from app.agent.support_agent import AgentResponse
from app.main import app, get_support_agent


class StubAgent:
    def __init__(self, response=None, error=None) -> None:
        self.response = response or AgentResponse(
            answer="Use the approved support sources.",
            sources=["https://support.microfocus.com/kb/doc.php?id=7024142"],
            tools_used=["search_support"],
        )
        self.error = error

    def answer(self, question: str):
        if self.error:
            raise self.error
        return self.response


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_chat_returns_structured_agent_response(client: TestClient) -> None:
    app.dependency_overrides[get_support_agent] = lambda: StubAgent()

    response = client.post(
        "/api/chat",
        json={"question": "Find support resources for Vertica OpenSSL errors"},
    )

    assert response.status_code == 200
    assert response.json()["answer"] == "Use the approved support sources."
    assert response.json()["tools_used"] == ["search_support"]
    assert response.headers["X-Request-ID"]


def test_chat_accepts_supplied_request_id(client: TestClient) -> None:
    app.dependency_overrides[get_support_agent] = lambda: StubAgent()

    response = client.post(
        "/api/chat",
        json={"question": "Vertica support"},
        headers={"X-Request-ID": "test-request-id"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "test-request-id"


@pytest.mark.parametrize("question", ["", "   "])
def test_chat_rejects_empty_question(client: TestClient, question: str) -> None:
    response = client.post("/api/chat", json={"question": question})

    assert response.status_code == 422


def test_chat_rejects_missing_question(client: TestClient) -> None:
    response = client.post("/api/chat", json={})

    assert response.status_code == 422


def test_chat_rejects_overlong_question(client: TestClient) -> None:
    app.dependency_overrides[get_support_agent] = lambda: StubAgent()

    response = client.post("/api/chat", json={"question": "x" * 201})

    assert response.status_code == 422


def test_chat_hides_internal_agent_failure(client: TestClient) -> None:
    app.dependency_overrides[get_support_agent] = lambda: StubAgent(
        error=RuntimeError("private stack trace detail")
    )

    response = client.post("/api/chat", json={"question": "Vertica support"})

    assert response.status_code == 503
    assert response.json() == {
        "detail": "The support assistant is temporarily unavailable"
    }
