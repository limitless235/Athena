"""Embedding generation for vector retrieval."""

from __future__ import annotations

import hashlib
import math
import os
from typing import Protocol

import httpx


class EmbeddingBackend(Protocol):
    @property
    def dimensions(self) -> int: ...

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashLocalEmbeddingBackend:
    """Deterministic local embeddings for tests and offline use."""

    def __init__(self, dimensions: int = 128) -> None:
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [_hash_to_vector(text, self._dimensions) for text in texts]


class OpenAIEmbeddingBackend:
    def __init__(self, model: str, api_key: str, dimensions: int = 1536) -> None:
        self._model = model
        self._api_key = api_key
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self._model, "input": texts},
            )
            response.raise_for_status()
            payload = response.json()
        data = sorted(payload["data"], key=lambda item: item["index"])
        return [item["embedding"] for item in data]


class EmbeddingService:
    def __init__(self, backend: EmbeddingBackend) -> None:
        self._backend = backend

    @property
    def dimensions(self) -> int:
        return self._backend.dimensions

    @classmethod
    def from_config(cls, *, embedding_model: str, dimensions: int = 128) -> EmbeddingService:
        api_key = os.environ.get("OPENAI_API_KEY")
        if embedding_model.startswith("openai:") and api_key:
            model = embedding_model.removeprefix("openai:")
            return cls(OpenAIEmbeddingBackend(model=model, api_key=api_key, dimensions=dimensions))
        return cls(HashLocalEmbeddingBackend(dimensions=dimensions))

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self._backend.embed(texts)

    async def embed_one(self, text: str) -> list[float]:
        vectors = await self.embed([text])
        return vectors[0]


def _hash_to_vector(text: str, dimensions: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    seed = digest
    while len(values) < dimensions:
        for byte in seed:
            values.append((byte / 127.5) - 1.0)
            if len(values) >= dimensions:
                break
        seed = hashlib.sha256(seed).digest()
    norm = math.sqrt(sum(value * value for value in values)) or 1.0
    return [value / norm for value in values]
