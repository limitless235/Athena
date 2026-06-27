
import pytest
from athena.contracts.context import ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.requests import ConsultationRequest
from athena.providers.provider_base import HealthStatus, ProviderMetadata


class MockProvider:
    provider_id = "anthropic"

    @property
    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(provider_id="anthropic", display_name="Mock")

    async def complete(self, request: ProviderRequest, *, cancellation_token=None) -> ProviderResponse:
        return ProviderResponse(
            request_id=request.request_id,
            content=(
                '{"summary":"Use a dedicated auth boundary","reasoning":"Clear separation helps",'
                '"recommendations":["Split auth into service and middleware"],'
                '"risks":["Migration effort"],"confidence":0.9,"next_steps":["Draft module map"]}'
            ),
            usage=TokenUsage(input_tokens=10, output_tokens=20, total_tokens=30),
            cost_usd=0.01,
            latency_ms=5,
        )

    async def complete_stream(self, request, *, cancellation_token=None):
        response = await self.complete(request, cancellation_token=cancellation_token)
        yield response

    async def health_check(self) -> HealthStatus:
        return HealthStatus(healthy=True)

    def estimate_cost(self, usage, model) -> float:
        return 0.01

    def estimate_tokens(self, text, model) -> int:
        return len(text) // 4


@pytest.mark.asyncio
async def test_consultation_engine_end_to_end(runtime) -> None:
    runtime.provider_registry.register(MockProvider())
    request = ConsultationRequest(
        advisor_type="architecture",
        question="Should we split the auth module?",
    )
    result = await runtime.engine.consult(request)
    assert result.summary
    assert result.recommendations
    assert result.execution is not None
    assert result.execution.models_used
