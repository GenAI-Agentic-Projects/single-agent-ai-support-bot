# OpenText Support AI Agent

## Overview

FastAPI application combining product catalogue search, support resource search, and a controlled OpenText support agent.

## Architecture

```text
Frontend -> /api/chat -> SupportAgent -> controlled tools -> OpenText sources
```

See [Architecture.md](Architecture.md).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/`.

## AWS POC deployment

The Terraform stack is in [infrastructure/terraform](infrastructure/terraform). It deploys the app to ECS Fargate behind a public HTTP Application Load Balancer, stores container images in ECR, and sends container logs to CloudWatch Logs. It reuses the account's **default VPC and its subnets**; tasks receive public IPs so they can reach AWS APIs, OpenAI, and the OpenText endpoints without NAT gateways. The ALB is internet-facing. This keeps the POC small, but is not a production network design.

Create a Secrets Manager secret first. Its secret value must be the OpenAI API key as a plain string, because ECS injects the value into `LLM_API_KEY`. Then build and push the app image to the ECR repository created by Terraform. For the first deployment, create the ECR repository with Terraform, push the image, and apply again with that image URI:

```bash
cd infrastructure/terraform
terraform init
terraform apply -target=aws_ecr_repository.app \
  -var='openai_secret_arn=arn:aws:secretsmanager:REGION:ACCOUNT_ID:secret:SECRET_NAME'
```

Authenticate Docker to ECR, build and push `Dockerfile` using the resulting repository URL, then deploy the stack with that image:

```bash
terraform apply \
  -var='openai_secret_arn=arn:aws:secretsmanager:REGION:ACCOUNT_ID:secret:SECRET_NAME' \
  -var='container_image=ECR_REPOSITORY_URL:TAG'
```

Set `aws_region`, `environment`, `desired_task_count`, and `container_port` with `-var` or a local, untracked `.tfvars` file as needed. Terraform outputs the ALB DNS name, ECR URL, and ECS cluster and service names. The stack assumes the selected region has a default VPC with usable subnets. For production, use dedicated private subnets across at least two Availability Zones, public subnets for the ALB, NAT or VPC endpoints for task egress, HTTPS with an ACM certificate, restricted ingress, autoscaling, alarms/notifications, and a remote encrypted Terraform state backend with locking.

## Configuration

Local secrets belong in ignored `.env`; safe placeholders belong in `.env.example`.

- OpenText: `OPENTEXT_BASE_URL`, `OPENTEXT_SEARCH_URL`, `OPENTEXT_PRODUCT_CATALOG_URL`
- LLM: `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`
- LangSmith: `LANGSMITH_API_KEY`, `LANGSMITH_TRACING`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT`
- Controls: `LLM_TIMEOUT_SECONDS`, `LLM_TEMPERATURE`, `LLM_MAX_OUTPUT_TOKENS`

Never commit `.env` or API keys.

## Run tests

```bash
pytest
python evals/run_evals.py
```

## Data Sources

- Support search: IDOL at `OPENTEXT_SEARCH_URL`
- Product catalogue: public HTML at `OPENTEXT_PRODUCT_CATALOG_URL`
- Product HTML parsing is an implementation dependency until an official API is available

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

## Agent Design

The chat agent uses two bounded OpenText tools. See [AGENT.md](AGENT.md) for the runtime flow, tool limits, and current model configuration.

## Architecture Decisions

See [Architecture.md](Architecture.md) for live retrieval vs RAG, controlled tools, single-agent design, HTML catalogue adaptation, and deployment choice.

## Security Considerations

- `.env` is ignored and secrets are not committed
- Outbound hosts are restricted/configuration-controlled
- Provider and upstream exceptions are not returned verbatim
- Full prompts and authorization headers are not logged
- LangSmith tracing must use redaction controls for production prompt/content data
- Both product and support tools are deterministic and have no arbitrary URL, shell, file, or code capabilities

## Evaluation Approach

[evals/run_evals.py](evals/run_evals.py) runs 18 deterministic cases across product lookup, support lookup, no-result, unsupported, ambiguous, injection, and hallucination-resistance categories.

## Actual Evaluation Results

Saved results: [evals/results.md](evals/results.md). Mocked run: 18/18 passed. These are not live LLM or OpenText accuracy claims.

## Operating Model

Structured logs include request ID, endpoint, status, latency, tool name, tool success, and result count. No full prompt text is logged by default.

## Known Limitations

- Public product catalogue depends on HTML structure
- Support source access and entitlements may require authentication
- No authentication, caching, retries, durable memory, or infrastructure hardening
- Live product/support coverage and model quality are not fully certified

## Production-Readiness Gaps

- Authentication and authorization
- Rate limits, retries, and dependency health checks
- Secret manager and key rotation
- Redacted LangSmith tracing, alerting, and metrics
- Deployment, CI/CD, load testing, and infrastructure provisioning

## Future Enhancements

- Replace HTML product parsing with an official API
- Improve grounding evidence and source ranking
- Add container, Terraform, and CI/CD milestones
- Expand live evaluation coverage

## AI-Assisted Development Statement

Architecture, security, prompts, source quality, and deployment decisions require human review. AI assistance does not replace validation or operational ownership.
