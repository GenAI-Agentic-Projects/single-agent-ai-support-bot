from langchain_core.messages import AIMessage
import pytest

from app.agent.support_agent import AgentResponse, SupportAgent


class StubAgentTools:
    def __init__(self) -> None:
        self.calls = []

    def search_products(self, query: str):
        self.calls.append(("search_products", {"query": query}))
        return [
            {
                "name": "Analytics Database",
                "url": "https://my.opentext.com/support/products/analytics-database",
                "identifier": "analytics-database",
            }
        ]

    def search_support(self, query: str, limit: int = 5):
        self.calls.append(("search_support", {"query": query, "limit": limit}))
        return [
            {
                "id": "123",
                "title": "Vertica guide",
                "source": "OpenText",
                "url": "https://support.microfocus.com/kb/doc.php?id=7024142",
            }
        ]


class StubBoundModel:
    def __init__(self, responses) -> None:
        self.responses = iter(responses)

    def invoke(self, messages):
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


class StubModel:
    def __init__(self, responses) -> None:
        self.responses = responses
        self.bound_tools = None

    def bind_tools(self, tools):
        self.bound_tools = tools
        return StubBoundModel(self.responses)


def tool_call(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


def test_agent_uses_registered_support_tool_and_returns_sources() -> None:
    stub_tools = StubAgentTools()
    model = StubModel(
        [
            tool_call("search_support", {"query": "vertica", "limit": 5}, "call-1"),
            AIMessage(content="The support catalogue returned a Vertica guide."),
        ]
    )
    agent = SupportAgent(tools=stub_tools, model=model)

    response = agent.answer("How do I use Vertica?")

    assert isinstance(response, AgentResponse)
    assert response.answer == "The support catalogue returned a Vertica guide."
    assert response.sources == ["https://support.microfocus.com/kb/doc.php?id=7024142"]
    assert response.tools_used == ["search_support"]
    assert stub_tools.calls == [("search_support", {"query": "vertica", "limit": 5})]


def test_agent_can_use_only_registered_tool_names() -> None:
    stub_tools = StubAgentTools()
    model = StubModel(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "run_shell",
                        "args": {"command": "echo unsafe"},
                        "id": "bad-call",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="I cannot use that capability."),
        ]
    )
    agent = SupportAgent(tools=stub_tools, model=model)

    response = agent.answer("Run a command")

    assert response.tools_used == []


def test_agent_stops_after_tool_call_limit() -> None:
    stub_tools = StubAgentTools()
    model = StubModel(
        [tool_call("search_products", {"query": "vertica"}, f"call-{index}") for index in range(6)]
    )
    agent = SupportAgent(tools=stub_tools, model=model, max_tool_calls=2)

    response = agent.answer("Find Vertica")

    assert response.tools_used == ["search_products"]
    assert len(stub_tools.calls) == 2
    assert "tool-call limit" in response.answer


def test_agent_handles_provider_failure_cleanly() -> None:
    model = StubModel([RuntimeError("private provider detail")])
    agent = SupportAgent(tools=StubAgentTools(), model=model)

    response = agent.answer("How do I use Vertica?")

    assert response.answer == "The model provider is currently unavailable."
    assert response.sources == []


@pytest.mark.parametrize("question", ["", "   ", "x" * 201])
def test_agent_rejects_invalid_question(question: str) -> None:
    agent = SupportAgent(tools=StubAgentTools(), model=StubModel([]))

    with pytest.raises(ValueError):
        agent.answer(question)
