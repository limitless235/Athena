"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from athena.bootstrap import create_athena_runtime


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "README.md").write_text("# Demo\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("def main():\n    pass\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
async def runtime(workspace: Path):
    runtime = await create_athena_runtime(workspace)
    yield runtime
    await runtime.shutdown()
