# Document 7 — Provider SDK Specification

All providers implement the `Provider` protocol ([interfaces.md](./interfaces.md)). Registration via `config/models.yaml` — no code changes to add a model entry pointing at an existing provider adapter.

---

## Provider Interface

### Required Methods

| Method | Description |
|--------|-------------|
| `complete(request) -> ProviderResponse` | Synchronous completion (async method) |
| `complete_stream(request) -> AsyncIterator[StreamChunk]` | Token streaming |
| `health_check() -> HealthStatus` | Liveness + auth validation |
| `estimate_cost(usage, model) -> float` | USD estimate from registry pricing |
| `estimate_tokens(text, model) -> int` | Pre-flight token count |

### Properties

| Property | Type | Description |
|----------|------|-------------|
| `provider_id` | `str` | Stable id: `anthropic`, `openai`, `google`, `ollama`, `deepseek` |
| `metadata` | `ProviderMetadata` | capabilities, supported features |

---

## ProviderMetadata

| Field | Type |
|-------|------|
| `provider_id` | `str` |
| `display_name` | `str` |
| `supports_streaming` | `bool` |
| `supports_system_prompt` | `bool` |
| `supports_json_mode` | `bool` |
| `max_context_tokens` | `int` |
| `default_timeout_ms` | `int` |
| `requires_api_key` | `bool` |
| `network_required` | `bool` |

---

## HealthStatus

| Field | Type |
|-------|------|
| `healthy` | `bool` |
| `latency_ms` | `int` |
| `message` | `str \| None` |
| `checked_at` | `datetime` |

**Health check behavior:**

| Provider | Check method |
|----------|--------------|
| Cloud (Anthropic, OpenAI, Google) | Minimal models list or 1-token completion |
| Ollama | `GET /api/tags` |
| Unconfigured | `healthy=false`, message "API key not set" |

Cache health results 60s per provider.

---

## Streaming

```python
@dataclass(frozen=True)
class StreamChunk:
    content: str
    finish_reason: str | None = None
    usage: TokenUsage | None = None  # final chunk only
```

- Adapter accumulates chunks; `ConsultationEngine` may log progress.
- On stream error mid-flight: return partial if >50% tokens; else retry.

---

## Token Estimation

| Provider | Strategy |
|----------|----------|
| OpenAI | `tiktoken` for known models |
| Anthropic | official tokenizer or char/4 fallback |
| Google | API countTokens if available; else estimate |
| Ollama | model-specific; char/4 fallback |

Expose via `TokenCounter` injected into `TokenBudgetManager`.

---

## Cost Estimation

Pricing from `config/models.yaml`:

```yaml
models:
  claude-opus-tier:
    provider: anthropic
    api_model: claude-opus-4-20250514
    pricing:
      input_per_1m: 15.0
      output_per_1m: 75.0
```

`estimate_cost = (input/1e6 * input_rate) + (output/1e6 * output_rate)`.

Local providers (Ollama): cost = 0.

---

## Rate Limits

Provider adapter catches HTTP 429; maps to `RateLimitError(retry_after_ms)`.

`ConsultationEngine` consults `retry_policy` before retry.

Optional: token bucket per provider in `ProviderRegistry` (Phase 4).

---

## Capability Discovery

Models declare capabilities in YAML. Provider adapter validates at startup:

- If model requires `vision` but adapter lacks support → registry warning, exclude model.

Future: runtime query provider model list API; diff against YAML.

---

## Cancellation

Pass `cancellation_token` to HTTP client (httpx `AsyncClient` with abort).

Ollama: close stream connection.

---

## Retries

**Inside adapter:** none (engine owns retry policy).

**Adapter responsibility:** classify errors:

| Exception | retryable |
|-----------|-----------|
| `RateLimitError` | yes |
| `TimeoutError` | yes |
| `ProviderServerError` (5xx) | yes |
| `ProviderAuthError` | no |
| `InvalidRequestError` | no |

---

## Authentication

| Provider | Env var | Header |
|----------|---------|--------|
| anthropic | `ANTHROPIC_API_KEY` | `x-api-key` |
| openai | `OPENAI_API_KEY` | `Authorization: Bearer` |
| google | `GOOGLE_API_KEY` | query param or header per SDK |
| ollama | — | none |
| deepseek | `DEEPSEEK_API_KEY` | Bearer |

Adapters read from `ProviderConfig` injected at bootstrap — never from request payload.

---

## Provider Registration

**Module:** `athena/providers/registry.py`

```yaml
# config/models.yaml
models:
  gpt-reasoning-tier:
    provider: openai
    api_model: gpt-4.1
    capabilities: [debugging, documentation, fast_reasoning]
    pricing: { input_per_1m: 2.0, output_per_1m: 8.0 }
```

```python
ProviderRegistry.register("anthropic", AnthropicProvider(config))
```

---

## Adapter Implementation Checklist

Each file under `athena/providers/`:

- [ ] Implements `Provider` protocol
- [ ] Maps `ProviderRequest.messages` to native API format
- [ ] Normalizes response to `ProviderResponse`
- [ ] Redacts secrets in logs
- [ ] Unit tests with mocked HTTP (respx/pytest-httpx)
- [ ] Integration test gated on env var (`@pytest.mark.integration`)

---

## Future Multimodal Support

Extend `ProviderRequest`:

```python
attachments: list[Attachment]  # Phase 5+

@dataclass
class Attachment:
    type: Literal["image", "file"]
    mime_type: str
    data_base64: str | None
    path: str | None  # local only, never sent to cloud if privacy mode
```

Capability flag: `vision`, `pdf`. Router filters models without flag.

---

## Pitfalls

- Do not hardcode model API strings in Python — always from YAML `api_model`.
- Ollama model pull is out of scope — health check reports missing model clearly.
- Google/OpenAI SDK version pinning in `pyproject.toml` — abstract behind adapter.

---

## Extension Point

New provider in 3 steps:

1. Implement `Provider` in `athena/providers/newprovider.py`
2. Register in `bootstrap.py`
3. Add models to `config/models.yaml`

No changes to `ModelRouter` or `ConsultationEngine`.
