
from uuid import uuid4

import pytest
from athena.config.loader import load_advisor_profiles
from athena.contracts.context import ProviderRequest, ProviderResponse, TokenUsage
from athena.contracts.planning import ModelRef
from athena.contracts.results import ParsedAdvice
from athena.core.response_parser import ResponseParser


def test_response_parser_json_block() -> None:
    parser = ResponseParser()
    profile = load_advisor_profiles()["architecture"]
    raw = """```json
{
  "summary": "Split auth by concern",
  "reasoning": "Current module mixes concerns",
  "recommendations": ["Extract token service"],
  "risks": ["Temporary duplication"],
  "confidence": 0.82,
  "next_steps": ["Define module boundaries"]
}
```"""
    request = ProviderRequest(
        model=ModelRef(
            provider_id="anthropic",
            model_id="claude-architecture",
            api_model="claude-sonnet-4-20250514",
            capabilities=["architecture"],
        ),
        messages=[],
    )
    parsed = parser.parse(
        raw,
        advisor_profile=profile,
        provider_response=ProviderResponse(
            request_id=request.request_id,
            content=raw,
            usage=TokenUsage(),
        ),
    )
    assert parsed.summary == "Split auth by concern"
    assert parsed.recommendations == ["Extract token service"]


def test_response_parser_markdown_fallback() -> None:
    parser = ResponseParser()
    profile = load_advisor_profiles()["architecture"]
    raw = "## Summary\nUse boundaries\n\n## Recommendations\n- Split modules\n\n## Risks\n- Migration"
    parsed = parser.parse(
        raw,
        advisor_profile=profile,
        provider_response=ProviderResponse(
            request_id=uuid4(),
            content=raw,
            usage=TokenUsage(),
        ),
    )
    assert "boundaries" in parsed.summary
    assert parsed.recommendations == ["Split modules"]


def test_merge_consensus_deduplicates_recommendations() -> None:
    parser = ResponseParser()
    first = ParsedAdvice(summary="A", recommendations=["One", "Two"], confidence=0.8)
    second = ParsedAdvice(summary="B", recommendations=["Two", "Three"], confidence=0.6)
    merged = parser.merge_consensus([first, second])
    assert merged.recommendations == ["One", "Two", "Three"]
    assert merged.confidence == pytest.approx(0.7)
