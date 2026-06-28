"""Text chunking for embedding index."""

from __future__ import annotations

from dataclasses import dataclass

from athena.providers.provider_base import estimate_tokens_simple

DEFAULT_CHUNK_TOKENS = 512
DEFAULT_OVERLAP_TOKENS = 64


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str
    token_count: int


def _tokens_to_chars(tokens: int) -> int:
    return max(tokens * 4, 1)


def chunk_text(
    content: str,
    *,
    chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
) -> list[TextChunk]:
    if not content.strip():
        return []
    chunk_chars = _tokens_to_chars(chunk_tokens)
    overlap_chars = _tokens_to_chars(overlap_tokens)
    if chunk_chars <= overlap_chars:
        overlap_chars = 0
    chunks: list[TextChunk] = []
    start = 0
    index = 0
    while start < len(content):
        end = min(start + chunk_chars, len(content))
        text = content[start:end]
        chunks.append(
            TextChunk(
                index=index,
                text=text,
                token_count=estimate_tokens_simple(text),
            )
        )
        if end >= len(content):
            break
        start = max(end - overlap_chars, start + 1)
        index += 1
    return chunks
