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

## Submission Exclusions

This submission is a focused proof of concept. The following capabilities are intentionally out of scope and should not be assumed to exist:

- **User authentication and login:** There are no user accounts, sign-in flow, roles, or API authorization. The application endpoints are not protected for individual users.
- **Application-managed secrets storage:** The application has no secret vault or key-management UI. The OpenAI API key must be provisioned separately in AWS Secrets Manager and is injected into the ECS task at runtime; rotation workflows are not included.
- **Multi-region resiliency:** Deployment is limited to one AWS region and uses the default VPC. Cross-region failover, replicated data, and disaster-recovery automation are not provided.
- **Detailed infrastructure monitoring:** CloudWatch container logs and a basic unhealthy-target alarm are included, but there are no dashboards, notification routes, service-level objectives, distributed traces, or comprehensive application metrics.
- **Durable application data:** There is no database, Redis/cache, persistent conversation history, or user profile storage. Conversation state is not retained between requests.
- **Production network and transport security:** The POC uses a public HTTP load balancer and public-IP tasks in the default VPC. Private subnets, HTTPS/TLS certificates, WAF, and tightly controlled outbound egress are not configured.
- **Advanced traffic and abuse controls:** Rate limiting, quotas, bot protection, and per-user usage controls are not implemented.
- **Production operations and release controls:** Automated scaling, deployment approvals, canary/blue-green releases, backup/restore procedures, and a tested rollback process are outside this submission.

These omissions keep the POC small; they must be addressed according to the application's security, availability, and operational needs before production use.
