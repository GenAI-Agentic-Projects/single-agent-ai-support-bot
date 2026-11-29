# Support Agent

## Runtime flow

`POST /api/chat` creates a `SupportAgent` with the support and product services. The agent sends the system prompt and one user question to the configured chat model, with two approved tools bound. It can make at most four tool calls, then returns an answer, source URLs, and the tools used. Conversation state is not retained between requests.

```text
/api/chat → SupportAgent → chat model ↔ AgentTools → OpenText services
```

## Tools

| Tool | Purpose | Input and result limits |
| --- | --- | --- |
| `search_products` | Searches the public OpenText product catalogue through the HTML adapter. | Query: 1–200 characters; at most 20 results. |
| `search_support` | Searches OpenText IDOL support resources. | Query: 1–200 characters; `limit` defaults to 5 and must be 1–50. |

`AgentTools` validates arguments, calls deterministic services, and converts upstream failures to generic tool errors. The model cannot supply URLs or invoke arbitrary network, shell, or file operations.

## Model and configuration

The chat agent uses LangChain `ChatOpenAI`. Current local configuration is OpenAI `gpt-4o-mini` at `https://api.openai.com/v1`; the model can be changed with `LLM_PROVIDER`, `LLM_MODEL`, and `LLM_BASE_URL`. The API key comes from `LLM_API_KEY`. Temperature, output-token limit, and request timeout are also configurable. `OpenAIProvider` is implemented separately but is not used by the current `SupportAgent` path.

LangSmith tracing is optional and configured through `LANGSMITH_*`. Review tracing and redact sensitive prompt or content data before enabling it in production.

## Grounding and safeguards

- The system prompt requires answers to use approved OpenText results and to say when evidence is insufficient.
- Tool dispatch only accepts the two registered tool names; tool schemas and service-level validation bound inputs and results.
- The model loop is capped at four tool calls per request.
- Provider and tool exceptions are returned as generic messages. Logs record tool name, outcome, result count, and latency, not the full prompt.

Implementation: [app/agent/support_agent.py](app/agent/support_agent.py), [app/tools/agent_tools.py](app/tools/agent_tools.py), [app/config.py](app/config.py).
