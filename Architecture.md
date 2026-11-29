# Architecture Decision Records

## ADR-001: Live Retrieval vs RAG

**Status:** Accepted

**Decision:** Use live retrieval for the POC instead of embedding a static corpus.

**Reason:** Approved source URLs and support records can change. Live tool calls preserve source freshness and make failures observable.

**Trade-off:** Higher latency and dependency risk; no local retrieval index.

## ADR-002: Controlled Tools

**Status:** Accepted

**Decision:** Expose only `search_products` and `search_support` to the agent.

**Reason:** It prevents arbitrary HTTP, shell, file, code, and browser capabilities while keeping the agent grounded in approved services.

## ADR-003: Single-Agent Design

**Status:** Accepted

**Decision:** Use one LangChain support agent with a bounded native tool loop.

**Reason:** The current scope does not require orchestration or multi-agent coordination.

**Trade-off:** Limited decomposition and no persistent conversation memory.

## ADR-004: HTML Product Catalogue Adapter

**Status:** Accepted

**Decision:** Retrieve and parse the public product catalogue HTML with Python's standard parser.

**Reason:** No documented public JSON catalogue API was found during exploration.

**Trade-off:** Markup changes can break discovery; production migration should prefer an official structured API.

## ADR-005: Deployment Choice

**Status:** Accepted for POC

**Decision:** Deploy FastAPI and static frontend as one Uvicorn process.

**Reason:** It minimizes infrastructure, keeps `/api/*` same-origin, and matches the small POC scope.

**Trade-off:** Not independently scalable, and infrastructure/container/production hardening is still required.
