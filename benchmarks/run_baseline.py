#!/usr/bin/env python3
"""Benchmark baseline for Athena runtime subsystems."""

from __future__ import annotations

import asyncio
import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

from athena.bootstrap import create_athena_runtime
from athena.contracts.requests import ConsultationRequest
from tests.helpers.mock_provider import MockProvider


async def _timed(label: str, func, iterations: int = 5) -> dict[str, float | str]:
    samples_ms: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        await func()
        samples_ms.append((time.perf_counter() - started) * 1000)
    return {
        "label": label,
        "iterations": iterations,
        "mean_ms": round(statistics.mean(samples_ms), 3),
        "p95_ms": round(sorted(samples_ms)[max(0, int(len(samples_ms) * 0.95) - 1)], 3),
    }


async def main() -> None:
    workspace = Path(__file__).resolve().parents[1]
    runtime = await create_athena_runtime(workspace)
    runtime.provider_registry.register(MockProvider())

    results: list[dict[str, float | str]] = []
    results.append(
        await _timed("project_memory_index_full", lambda: runtime.project_memory.index(mode="full"), 3)
    )
    results.append(
        await _timed(
            "project_memory_status_freshness",
            lambda: runtime.project_memory.status_freshness(),
            10,
        )
    )
    results.append(
        await _timed(
            "consultation_engine_consult_cached",
            lambda: runtime.engine.consult(
                ConsultationRequest(advisor_type="architecture", question="Benchmark question?")
            ),
            5,
        )
    )

    output = {
        "schema_version": "1.0.0",
        "recorded_at": datetime.now(tz=UTC).isoformat(),
        "workspace": str(workspace),
        "results": results,
    }
    results_dir = workspace / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    output_path = results_dir / "baseline.json"
    output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))
    await runtime.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
