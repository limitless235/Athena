"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from athena.bootstrap import create_athena_runtime
from tests.helpers.git_repo import git_commit_all, init_git_repo
from tests.helpers.mock_provider import MockProvider


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "README.md").write_text("# Demo\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("def main():\n    pass\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def git_workspace(workspace: Path) -> Path:
    init_git_repo(workspace)
    git_commit_all(workspace, "Initial commit")
    return workspace


@pytest.fixture
async def runtime(workspace: Path):
    instance = await create_athena_runtime(workspace)
    yield instance
    await instance.shutdown()


@pytest.fixture
async def git_runtime(git_workspace: Path):
    instance = await create_athena_runtime(git_workspace)
    yield instance
    await instance.shutdown()


@pytest.fixture
def mock_provider() -> MockProvider:
    return MockProvider()


@pytest.fixture
async def runtime_with_mock(git_runtime, mock_provider: MockProvider):
    git_runtime.provider_registry.register(mock_provider)
    yield git_runtime, mock_provider
