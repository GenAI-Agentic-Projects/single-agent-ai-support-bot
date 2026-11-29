from fastapi.testclient import TestClient

from app.agent.support_agent import AgentResponse
from app.main import app, get_support_agent


class StubAgent:
    def __init__(self, error=None) -> None:
        self.error = error

    def answer(self, question: str):
        if self.error:
            raise self.error
        return AgentResponse(
            answer="Use the approved support source.",
            sources=["https://support.microfocus.com/kb/doc.php?id=7024142"],
            tools_used=["search_support"],
        )


def test_root_serves_frontend() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert "OpenText Support AI Assistant" in response.text


def test_static_assets_are_available() -> None:
    client = TestClient(app)

    styles = client.get("/static/styles.css")
    script = client.get("/static/app.js")

    assert styles.status_code == 200
    assert "text/css" in styles.headers["content-type"]
    assert script.status_code == 200
    assert "fetch(\"/api/chat\"" in script.text


def test_frontend_chat_success() -> None:
    app.dependency_overrides[get_support_agent] = lambda: StubAgent()
    client = TestClient(app)

    response = client.post(
        "/api/chat",
        json={"question": "Find support resources for Vertica"},
    )

    app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["sources"]


def test_frontend_chat_backend_failure() -> None:
    app.dependency_overrides[get_support_agent] = lambda: StubAgent(
        error=RuntimeError("private detail")
    )
    client = TestClient(app)

    response = client.post("/api/chat", json={"question": "Vertica support"})

    app.dependency_overrides.clear()
    assert response.status_code == 503
