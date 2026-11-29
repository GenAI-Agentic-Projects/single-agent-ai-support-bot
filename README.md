# OpenText Support AI Agent

Milestone 1 establishes the Python/FastAPI project scaffold and a health check.
No OpenText services or AI integrations are included yet.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The health endpoint is available at <http://127.0.0.1:8000/health> and returns
`{"status": "healthy"}`.

## Run tests

With the virtual environment activated and dependencies installed:

```bash
pytest
```

## OpenText search API exploration

Run the standalone, read-only explorer with:

```bash
python scripts/explore_opentext_search.py
```

The standalone explorer currently uses the IDOL search endpoint. A live
unauthenticated request returns HTTP `200` with `application/json` and
`autnresponse.response` set to `SUCCESS`. The requested wildcard query returned
five hits.

The top-level response is:

```text
autnresponse
  response = SUCCESS
  responsedata
    autn:numhits
    autn:hit[]
```

Each hit contains fields such as `autn:id`, `autn:title`, `autn:summary`,
`autn:reference`, `autn:database`, `autn:weight`, and optionally
`autn:content`. IDOL wraps scalar values in objects such as
`{"$": "value"}`. The explorer unwraps those values and prints a concise sample.
The script does not save response data or call an LLM.

## OpenText product catalogue exploration

Run the standalone catalogue inspector with:

```bash
python scripts/explore_product_catalog.py
```

The live catalogue page returned HTTP `200` with server-rendered Nuxt HTML,
`__NUXT_DATA__` page state, and Nuxt prerender JSON for the header and products
page labels. The downloaded HTML and disclosed prerender JSON contained no
product records or product URLs. Product names are therefore likely loaded by a
client-side catalogue/entitlements request, possibly requiring account context.

The most reliable approach is to identify and document the catalogue's actual
JSON API from browser network requests or OpenText documentation, rather than
parsing visible HTML. Until that API and its schema are confirmed, scraping
HTML is less reliable and should not be implemented. If no public structured
endpoint is available, a read-only Nuxt/HTML parser could be used as a fallback,
but it will remain fragile to markup and rendered-state changes.

## Product catalogue service

The catalogue service retrieves `OPENTEXT_PRODUCT_CATALOG_URL` as public HTML
and parses only product links that begin with `/support/products/`. It does not scrape the browser DOM, execute
JavaScript, accept arbitrary per-request URLs, or fabricate product records.
Matching is a deterministic, case-insensitive substring match and is capped at
20 results.

No documented public product JSON endpoint was found during exploration. The
public HTML page structure is therefore an implementation dependency. An account-
authenticated entitlement source may exist, but it is out of scope until the
endpoint and schema are documented.

## LLM provider abstraction

The lightweight [app/llm/base.py](app/llm/base.py) interface exposes only
`generate(system_prompt, user_prompt)`. [app/llm/openai_provider.py](app/llm/openai_provider.py)
implements that interface using an OpenAI-compatible chat-completions API.

LLM settings and secrets come from environment variables through Pydantic
Settings. `LLM_API_KEY` is stored as a Pydantic `SecretStr`; it must not be
added to source control or logged. The provider uses an explicit timeout,
low temperature, and a maximum token limit. It does not call tools, receive
OpenText search results, or create agent state.