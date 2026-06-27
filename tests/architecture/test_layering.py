"""Architectural layering enforcement tests."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "athena"

LAYER_RULES: dict[str, set[str]] = {
    "contracts": set(),
    "exceptions": set(),
    "providers": {"core", "mcp_server", "memory", "capabilities", "history", "bootstrap", "prompts"},
    "memory": {"mcp_server", "core", "bootstrap", "capabilities", "history", "prompts"},
    "core": {"mcp_server", "bootstrap"},
    "mcp_server": {"plugin"},
    "capabilities": {"mcp_server", "core", "memory", "bootstrap", "history", "prompts"},
    "config": {"mcp_server", "core", "memory", "bootstrap", "history", "prompts", "providers"},
    "history": {"mcp_server", "core", "bootstrap", "capabilities", "prompts"},
    "prompts": {"mcp_server", "core", "bootstrap", "memory", "capabilities", "history", "providers"},
    "bootstrap": {"mcp_server", "plugin"},
}


def _module_layer(module_path: Path) -> str:
    parts = module_path.relative_to(PACKAGE_ROOT).parts
    return parts[0] if parts else ""


def _imports_from_file(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("athena."):
            imports.add(node.module.split(".")[1])
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("athena."):
                    imports.add(alias.name.split(".")[1])
    return imports


def _collect_python_files(layer: str) -> list[Path]:
    layer_dir = PACKAGE_ROOT / layer
    if not layer_dir.exists():
        return []
    return sorted(layer_dir.rglob("*.py"))


@pytest.mark.parametrize("layer,forbidden", sorted(LAYER_RULES.items()))
def test_layer_forbidden_imports(layer: str, forbidden: set[str]) -> None:
    violations: list[str] = []
    for file_path in _collect_python_files(layer):
        imported_layers = _imports_from_file(file_path)
        bad = imported_layers & forbidden
        if bad:
            rel = file_path.relative_to(PACKAGE_ROOT)
            violations.append(f"{rel} imports forbidden layer(s): {sorted(bad)}")
    assert not violations, "\n".join(violations)


def test_contracts_never_import_runtime_modules() -> None:
    runtime_layers = {
        "core",
        "providers",
        "memory",
        "mcp_server",
        "bootstrap",
        "capabilities",
        "config",
        "history",
        "prompts",
    }
    violations: list[str] = []
    for file_path in _collect_python_files("contracts"):
        imported = _imports_from_file(file_path)
        bad = imported & runtime_layers
        if bad:
            violations.append(f"{file_path.name} imports {sorted(bad)}")
    assert not violations, "\n".join(violations)


def test_consultation_engine_stays_orchestrator_sized() -> None:
    engine_path = PACKAGE_ROOT / "core" / "consultation_engine.py"
    line_count = len(engine_path.read_text(encoding="utf-8").splitlines())
    assert line_count <= 250, f"consultation_engine.py grew to {line_count} lines; refactor before adding features"
