"""TypeScript/JavaScript symbol extraction."""

from __future__ import annotations

import re

from athena.memory.indexers.base import ExtractedSymbol

_FUNCTION_RE = re.compile(r"^(?:export\s+)?(?:async\s+)?function\s+(\w+)", re.MULTILINE)
_CLASS_RE = re.compile(r"^(?:export\s+)?class\s+(\w+)", re.MULTILINE)
_INTERFACE_RE = re.compile(r"^(?:export\s+)?interface\s+(\w+)", re.MULTILINE)
_CONST_FN_RE = re.compile(r"^(?:export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?\(", re.MULTILINE)


def extract_symbols(content: str) -> list[ExtractedSymbol]:
    symbols: list[ExtractedSymbol] = []
    patterns = (
        (_FUNCTION_RE, "function"),
        (_CLASS_RE, "class"),
        (_INTERFACE_RE, "interface"),
        (_CONST_FN_RE, "function"),
    )
    for pattern, kind in patterns:
        for match in pattern.finditer(content):
            symbols.append(
                ExtractedSymbol(
                    name=match.group(1),
                    kind=kind,
                    line=content[: match.start()].count("\n") + 1,
                )
            )
    return symbols
