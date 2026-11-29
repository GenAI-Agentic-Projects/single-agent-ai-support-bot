import json
import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.config import Settings, settings
from app.tools.agent_tools import AgentTools

logger = logging.getLogger("opentext-support.agent")


SYSTEM_PROMPT = """You are an OpenText Support Assistant.

Answer questions only using information obtained from the approved OpenText tools.
Do not invent products, documentation, troubleshooting steps, versions, or support recommendations.
If the approved tools do not provide enough information, clearly state that insufficient information was found.
Always include relevant source URLs when they are available.
Keep the answer concise.

You may use only search_products and search_support. Do not browse the web or construct arbitrary requests.
"""


class AgentResponse(BaseModel):
    answer: str
    sources: list[str] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)


class SupportAgent:
    MAX_TOOL_CALLS = 4

    def __init__(
        self,
        tools: AgentTools,
        config: Settings | None = None,
        model: Any | None = None,
        max_tool_calls: int = MAX_TOOL_CALLS,
    ) -> None:
        resolved_config = config or settings
        if max_tool_calls < 1:
            raise ValueError("max_tool_calls must be at least 1")
        if max_tool_calls > self.MAX_TOOL_CALLS:
            raise ValueError(f"max_tool_calls cannot exceed {self.MAX_TOOL_CALLS}")

        self._tools = tools
        self._max_tool_calls = max_tool_calls
        self._tool_results: list[Any] = []

        if model is not None:
            self._model = model
        else:
            if resolved_config.llm_api_key is None:
                raise RuntimeError("LLM API key is not configured")

            self._model = ChatOpenAI(
                model=resolved_config.llm_model,
                api_key=resolved_config.llm_api_key,
                base_url=resolved_config.llm_base_url,
                temperature=resolved_config.llm_temperature,
                max_tokens=resolved_config.llm_max_output_tokens,
                timeout=resolved_config.llm_timeout_seconds,
            )

        self._langchain_tools = self._build_langchain_tools()

    def _build_langchain_tools(self) -> list[StructuredTool]:
        return [
            StructuredTool.from_function(
                name="search_products",
                description="Search the approved OpenText product catalogue.",
                args_schema=None,
                func=self._search_products,
            ),
            StructuredTool.from_function(
                name="search_support",
                description="Search approved OpenText support resources.",
                args_schema=None,
                func=self._search_support,
            ),
        ]

    def _search_products(self, query: str) -> list[dict[str, Any]]:
        return self._tools.search_products(query)

    def _search_support(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        return self._tools.search_support(query, limit)

    def answer(self, question: str) -> AgentResponse:
        if not question or not question.strip():
            raise ValueError("question must not be blank")
        if len(question) > 200:
            raise ValueError("question must not exceed 200 characters")

        self._tool_results = []
        messages: list[Any] = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=question.strip()),
        ]
        tools_used: list[str] = []
        tool_call_count = 0

        try:
            bound_model = self._model.bind_tools(self._langchain_tools)

            for _ in range(self._max_tool_calls + 1):
                response = bound_model.invoke(messages)

                if not isinstance(response, AIMessage):
                    response = AIMessage(content=str(response))

                tool_calls = getattr(response, "tool_calls", [])
                if not tool_calls:
                    return self._build_response(
                        str(response.content).strip(),
                        tools_used,
                    )

                messages.append(response)

                for tool_call in tool_calls:
                    if tool_call_count >= self._max_tool_calls:
                        return self._build_response(
                            "The approved OpenText sources did not provide enough information after the tool-call limit was reached.",
                            tools_used,
                        )

                    name = tool_call.get("name")
                    args = tool_call.get("args", {})
                    tool_call_id = tool_call.get("id", "tool-call")

                    tool = next(
                        (candidate for candidate in self._langchain_tools if candidate.name == name),
                        None,
                    )
                    if tool is None:
                        continue

                    tool_call_count += 1
                    tools_used.append(name)
                    tool_started = time.perf_counter()
                    try:
                        result = tool.invoke(args)
                        self._tool_results.append(result)
                        success = True
                        result_count = len(result) if isinstance(result, list) else 1
                    except Exception:
                        result = {"error": "The approved OpenText tool failed"}
                        success = False
                        result_count = 0

                    logger.info(json.dumps({
                        "event": "tool_invoked",
                        "tool": name,
                        "success": success,
                        "result_count": result_count,
                        "latency_ms": round((time.perf_counter() - tool_started) * 1000, 2),
                    }))

                    messages.append(
                        ToolMessage(
                            content=json.dumps(result, ensure_ascii=False),
                            tool_call_id=tool_call_id,
                            name=name,
                        )
                    )

        except Exception:
            return AgentResponse(
                answer="The model provider is currently unavailable.",
                sources=[],
                tools_used=tools_used,
            )

        return self._build_response(
            "The approved OpenText sources did not provide enough information.",
            tools_used,
        )

    def _build_response(self, answer: str, tools_used: list[str]) -> AgentResponse:
        sources = self._extract_sources(self._tool_results)
        if not answer:
            answer = "The approved OpenText sources did not provide enough information."
        return AgentResponse(
            answer=answer,
            sources=sources,
            tools_used=list(dict.fromkeys(tools_used)),
        )

    def _extract_sources(self, results: list[Any]) -> list[str]:
        sources: list[str] = []

        def visit(value: Any) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key.lower() in {"url", "source_url", "reference"}:
                        if isinstance(item, str) and item.startswith(("http://", "https://")):
                            if item not in sources:
                                sources.append(item)
                    visit(item)
            elif isinstance(value, list):
                for item in value:
                    visit(item)

        visit(results)
        return sources
