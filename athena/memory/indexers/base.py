"""Language indexer protocol."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExtractedSymbol:
    name: str
    kind: str
    line: int


class LanguageIndexer(Protocol):
    def extract_symbols(self, content: str) -> list[ExtractedSymbol]: ...
