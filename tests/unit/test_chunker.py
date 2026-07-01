"""Chunker tests."""

from __future__ import annotations

from athena.memory.chunker import chunk_text


def test_chunk_text_splits_long_content() -> None:
    content = "line\n" * 2000
    chunks = chunk_text(content, chunk_tokens=64, overlap_tokens=8)
    assert len(chunks) > 1
    assert chunks[0].index == 0


def test_chunk_text_empty_returns_empty() -> None:
    assert chunk_text("   ") == []
