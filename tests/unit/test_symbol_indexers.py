"""Symbol indexer tests."""

from __future__ import annotations

from athena.memory.indexers import python as python_indexer
from athena.memory.indexers import typescript as typescript_indexer


def test_python_symbol_extraction() -> None:
    content = "class AuthService:\n    def login(self):\n        pass\n"
    symbols = python_indexer.extract_symbols(content)
    names = {symbol.name for symbol in symbols}
    assert "AuthService" in names
    assert "login" in names


def test_typescript_symbol_extraction() -> None:
    content = "export class Client {}\nexport function connect() {}\n"
    symbols = typescript_indexer.extract_symbols(content)
    names = {symbol.name for symbol in symbols}
    assert "Client" in names
    assert "connect" in names
