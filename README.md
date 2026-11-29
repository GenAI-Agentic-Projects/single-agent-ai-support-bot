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

The example workflows are in [.github/workflows](.github/workflows/ci.yml). `ci.yml` runs for pull requests and pushes to `main`; it installs dependencies, runs Ruff and pytest, builds the Docker image, and checks Terraform formatting and validity. No dependency vulnerability scanner is configured in this repository, so CI does not add one.

`deploy.yml` is deliberately manual and can only deploy when dispatched on `main`. It calls the CI workflow first and stops if that quality gate fails. It builds and pushes a SHA-tagged image, creates a Terraform plan, and only applies when the operator checks the `apply` input. It does not trigger on merges or pushes. The ECR repository rejects tag overwrites, and a retry reuses an already-pushed SHA image.

### GitHub and AWS setup

Before using the deployment workflow:

1. Create an OpenAI API key secret in AWS Secrets Manager. Store the key as a plain string; the app receives it as `LLM_API_KEY`.
2. Create an encrypted, versioned S3 bucket for Terraform state in the deployment region. The workflow enables S3 native state locking with `use_lockfile`; no DynamoDB lock table is needed.
3. Create an ECR repository named `support-agent-poc` (or set the matching `ECR_REPOSITORY` variable). It must be in the same account and region as the assumed role. Bootstrap this repository once using the Terraform configuration before the first workflow run.
4. Configure GitHub OIDC as an identity provider in AWS IAM, then create a role whose trust policy permits `sts:AssumeRoleWithWebIdentity` for audience `sts.amazonaws.com` and subject `repo:OWNER/REPOSITORY:ref:refs/heads/main`. Give the role permission to push to the selected ECR repository, manage this Terraform stack's resources, read/write/delete the state and `.tflock` objects, and list the state bucket. Avoid static AWS access keys.
5. Add these GitHub **repository variables** (they are identifiers/configuration, not credentials):

   - `AWS_REGION`: deployment region
   - `AWS_ACCOUNT_ID`: AWS account ID used by the OIDC role
   - `AWS_ROLE_ARN`: role ARN assumed through OIDC
   - `ECR_REPOSITORY`: ECR repository name, normally `support-agent-poc`
   - `OPENAI_SECRET_ARN`: ARN of the existing Secrets Manager secret
   - `TF_STATE_BUCKET`: name of the pre-created state bucket

   No AWS access key or OpenAI key belongs in GitHub. Terraform inputs for environment (`poc`), desired task count (`1`), and container port (`8000`) are set in the workflow; change those `TF_VAR_*` values there if needed. The image URI is set from the ECR registry, repository, and commit SHA.

For initial ECR bootstrap, initialize the backend and create only the repository using an AWS-authenticated local Terraform session. Supply the required secret ARN and any valid placeholder image because the task image is not deployed by this targeted operation:

```bash
cd infrastructure/terraform
terraform init \
  -backend-config='bucket=STATE_BUCKET' \
  -backend-config='key=support-agent/poc/terraform.tfstate' \
  -backend-config='region=AWS_REGION' \
  -backend-config='encrypt=true' \
  -backend-config='use_lockfile=true'
terraform apply -target=aws_ecr_repository.app \
  -var='aws_region=AWS_REGION' \
  -var='openai_secret_arn=SECRET_ARN' \
  -var='container_image=public.ecr.aws/docker/library/python:3.12-slim'
```

Then in GitHub, open **Actions → Manual POC deployment**, select `main`, and run the workflow. Review the generated Terraform plan in the run log; leave `apply` unchecked for plan-only, or check it to apply after the CI gate passes. Deployment requires the pre-created state bucket, ECR repository, secret, OIDC provider, and role above.

Terraform outputs the ALB DNS name, ECR URL, and ECS cluster and service names. For production, add protected GitHub environments and required approvals, least-privilege IAM, remote state lifecycle/backup controls, dedicated private subnets across multiple Availability Zones, HTTPS, autoscaling, alert delivery, and a tested rollback strategy.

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
