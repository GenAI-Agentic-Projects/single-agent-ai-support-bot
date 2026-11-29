import httpx
import pytest

from app.clients.product_catalog_client import ProductCatalogUnavailableError
from app.llm.openai_provider import OpenAIProvider
from app.models.product import Product
from app.models.support import SupportResource
from app.tools.agent_tools import AgentTools, AgentToolValidationError, AgentToolUpstreamError


class StubProductService:
    def __init__(self, products=None, error=None):
        self.products = products or []
        self.error = error

    def search_products(self, query):
        if self.error:
            raise self.error
        return self.products


class StubSupportService:
    def search(self, text, start=1, max_results=5):
        return [SupportResource(id="123", title="Vertica guide", source="OpenText")]


def test_controlled_tools_return_valid_structured_results_and_reject_bad_args():
    tools = AgentTools(
        StubProductService([Product(name="Vertica", identifier="vertica")]),
        StubSupportService(),
    )
    assert tools.search_products("vertica") == [{"name": "Vertica", "url": None, "identifier": "vertica"}]
    assert tools.search_support("vertica", 5)[0]["title"] == "Vertica guide"
    with pytest.raises(AgentToolValidationError):
        tools.search_products("   ")


def test_controlled_tool_maps_upstream_failure():
    tools = AgentTools(StubProductService(error=ProductCatalogUnavailableError("private")), StubSupportService())
    with pytest.raises(AgentToolUpstreamError):
        tools.search_products("vertica")


def test_llm_provider_uses_mock_transport():
    def handler(request: httpx.Request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "test successful"}}]})

    from app.config import Settings
    config = Settings(_env_file=None, llm_provider="openai", llm_model="test-model", llm_api_key="test-key")
    provider = OpenAIProvider(config=config, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert provider.generate("System", "User") == "test successful"


def test_support_agent_is_bounded_and_handles_provider_failure():
    from langchain_core.messages import AIMessage
    from app.agent.support_agent import SupportAgent

    class StubModel:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            raise RuntimeError("private provider detail")

    agent = SupportAgent(tools=AgentTools(StubProductService(), StubSupportService()), model=StubModel(), max_tool_calls=2)
    response = agent.answer("Find Vertica")
    assert "provider is currently unavailable" in response.answer
