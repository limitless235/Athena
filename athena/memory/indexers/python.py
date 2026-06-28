"""Python symbol extraction."""

from __future__ import annotations

import re

from athena.memory.indexers.base import ExtractedSymbol

_CLASS_RE = re.compile(r"^\s*class\s+(\w+)", re.MULTILINE)
_FUNCTION_RE = re.compile(r"^\s*def\s+(\w+)", re.MULTILINE)
_ASYNC_FUNCTION_RE = re.compile(r"^\s*async\s+def\s+(\w+)", re.MULTILINE)


def extract_symbols(content: str) -> list[ExtractedSymbol]:
    symbols: list[ExtractedSymbol] = []
    for match in _CLASS_RE.finditer(content):
        symbols.append(
            ExtractedSymbol(name=match.group(1), kind="class", line=content[: match.start()].count("\n") + 1)
        )
    for match in _FUNCTION_RE.finditer(content):
        symbols.append(
            ExtractedSymbol(name=match.group(1), kind="function", line=content[: match.start()].count("\n") + 1)
        )
    for match in _ASYNC_FUNCTION_RE.finditer(content):
        symbols.append(
            ExtractedSymbol(
                name=match.group(1),
                kind="async_function",
                line=content[: match.start()].count("\n") + 1,
            )
        )
    return symbols
