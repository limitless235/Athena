"""Provider response parsing."""

from __future__ import annotations

import json
import re

from athena.contracts.context import ProviderResponse
from athena.contracts.profiles import AdvisorProfile
from athena.contracts.results import ParsedAdvice


class ResponseParser:
    def parse(
        self,
        raw_content: str,
        *,
        advisor_profile: AdvisorProfile,
        provider_response: ProviderResponse,
    ) -> ParsedAdvice:
        parsed = _parse_json_block(raw_content)
        if parsed is not None:
            return ParsedAdvice(
                summary=str(parsed.get("summary", "")),
                reasoning=str(parsed.get("reasoning", "")),
                recommendations=[str(item) for item in parsed.get("recommendations", [])],
                risks=[str(item) for item in parsed.get("risks", [])],
                confidence=float(parsed.get("confidence", 0.5)),
                next_steps=[str(item) for item in parsed.get("next_steps", [])],
            )
        return ParsedAdvice(
            summary=_extract_section(raw_content, "Summary") or raw_content[:500],
            reasoning=_extract_section(raw_content, "Reasoning") or "",
            recommendations=_extract_bullets(raw_content, "Recommendations"),
            risks=_extract_bullets(raw_content, "Risks"),
            confidence=0.5,
            next_steps=_extract_bullets(raw_content, "Next Steps"),
        )

    def merge_consensus(self, responses: list[ParsedAdvice]) -> ParsedAdvice:
        if not responses:
            return ParsedAdvice(summary="No advisor responses received.")
        if len(responses) == 1:
            return responses[0]
        summaries = [response.summary for response in responses if response.summary]
        recommendations: list[str] = []
        risks: list[str] = []
        for response in responses:
            recommendations.extend(response.recommendations)
            risks.extend(response.risks)
        unique_recommendations = list(dict.fromkeys(recommendations))
        unique_risks = list(dict.fromkeys(risks))
        avg_confidence = sum(response.confidence for response in responses) / len(responses)
        return ParsedAdvice(
            summary="Consensus summary:\n" + "\n".join(f"- {item}" for item in summaries),
            reasoning="Merged reasoning from multiple advisors.",
            recommendations=unique_recommendations,
            risks=unique_risks,
            confidence=avg_confidence,
            next_steps=[],
        )


def _parse_json_block(content: str) -> dict[str, object] | None:
    fenced = re.search(r"```json\s*(\{.*?\})\s*```", content, re.DOTALL)
    if fenced:
        try:
            data = json.loads(fenced.group(1))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
    try:
        data = json.loads(content)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _extract_section(content: str, heading: str) -> str | None:
    pattern = rf"##\s*{re.escape(heading)}\s*(.*?)(?:\n##|\Z)"
    match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else None


def _extract_bullets(content: str, heading: str) -> list[str]:
    section = _extract_section(content, heading)
    if not section:
        return []
    return [line.lstrip("-* ").strip() for line in section.splitlines() if line.strip().startswith(("-", "*"))]
