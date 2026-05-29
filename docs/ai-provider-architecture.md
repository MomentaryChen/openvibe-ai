# AI Provider Architecture

This document defines a vendor-agnostic AI integration architecture for openvibe-ai.
The goal is to support cost-aware routing, high availability failover, and future self-hosted deployments without changing domain logic.

## Goals

- Keep business logic independent from any single AI vendor.
- Route requests to the most cost-effective model for each task.
- Fail over quickly when provider outages, timeouts, or rate limits happen.
- Support cloud and local providers through the same interface.
- Provide telemetry for model quality, latency, cost, and fallback frequency.

## Non-goals

- Locking to one SDK.
- Hardcoding model names in endpoint handlers.
- Duplicating fallback logic across services.

## Core principles

- Domain services call only internal interfaces.
- Provider SDK usage stays inside adapter modules.
- Routing policy is configurable, testable, and observable.
- Prompt templates live in `packages/ai-engine/prompts/` as files.

## Suggested project layout

```text
packages/
  ai-engine/
    providers/
      base.py
      registry.py
      router.py
      fallback.py
      adapters/
        gemini-adapter.py
        openai-adapter.py
        anthropic-adapter.py
        ollama-adapter.py
    prompts/
      recommendation-system.md
      group-decision.md
```

## Provider abstraction

Define one stable interface and keep it small.

```python
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class InferenceRequest:
    task_type: str
    prompt: str
    temperature: float
    max_tokens: int
    metadata: dict[str, Any]


@dataclass
class InferenceResponse:
    text: str
    provider: str
    model: str
    latency_ms: int
    usage: dict[str, int]
    finish_reason: str


class AIProvider(Protocol):
    name: str

    async def infer(self, request: InferenceRequest) -> InferenceResponse:
        """Run one inference call and return normalized response."""
```

## Router and policy

Introduce a `ModelRouter` that decides provider/model per request.

Policy inputs:

- `task_type` (for example `simple-vibe`, `group-consensus`, `safety-check`)
- user tier or product mode
- latency SLO
- cost budget
- provider health state

Example policy behavior:

- Simple recommendation: Gemini Flash or Llama via Groq.
- Complex group decision: GPT-4o or Claude Sonnet tier.
- Privacy-sensitive tenant: local adapter first (Ollama/Mistral).

## Fallback strategy

Implement fallback once in a shared layer, never in endpoint handlers.

Recommended order per call:

1. Select primary `(provider, model)` from router policy.
2. Apply timeout guard.
3. If timeout/rate-limit/transient error, retry with jitter on same provider if policy allows.
4. If still failing, switch to backup provider.
5. Return successful response with fallback metadata.
6. If all candidates fail, return normalized internal error.

Minimum guarantees:

- bounded timeout per attempt
- bounded total request budget
- no infinite retry loops
- fallback reason included in telemetry

## FastAPI integration

Use dependency injection so endpoints receive a service that depends on abstractions.

```python
from fastapi import Depends, FastAPI

app = FastAPI()


def get_ai_service() -> "RecommendationAIService":
    return RecommendationAIService(router=model_router)


@app.post("/recommendations")
async def create_recommendations(
    payload: "RecommendationRequest",
    service: "RecommendationAIService" = Depends(get_ai_service),
) -> "RecommendationResponse":
    return await service.recommend(payload)
```

Do not import vendor SDK clients in FastAPI route files.

## Configuration model

Keep provider and routing config in settings (env/file), not code constants.

Suggested config fields:

- enabled providers list
- per-provider credentials
- default model per task type
- fallback chain per task type
- timeout and retry budgets
- local model endpoint settings

## Observability

Emit structured logs and metrics on every call:

- request id, task type
- selected provider/model
- latency, token usage, estimated cost
- retry count
- fallback triggered (bool + reason)
- final outcome status

Dashboards should track:

- provider success rate
- p95 latency by task type
- fallback rate by provider
- cost per 1k requests by route

## Error normalization

Adapters should map vendor-specific exceptions to internal categories:

- `timeout`
- `rate-limit`
- `auth`
- `invalid-request`
- `transient-provider-error`
- `unknown`

Router/fallback logic should branch on normalized categories only.

## Testing strategy

Required tests:

- unit tests for routing decisions by `task_type`
- unit tests for fallback ordering and timeout behavior
- contract tests for each adapter response normalization
- integration tests with mocked providers
- chaos test that forces one provider down and verifies seamless failover

## Rollout plan

1. Introduce abstraction interface and one adapter wrapper around current provider.
2. Move direct SDK calls from business services into adapters.
3. Add second provider adapter and fallback policy.
4. Add telemetry and fallback dashboards.
5. Add local-model adapter for self-hosted mode.

## Definition of done

- No domain service imports a vendor SDK directly.
- At least two providers can serve core recommendation flows.
- Automatic fallback works within configured latency budget.
- Routing and fallback behavior is configurable without code changes.
- Telemetry clearly shows cost, latency, and failover behavior.
