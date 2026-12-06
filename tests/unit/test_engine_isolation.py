"""Tests proving Engine A and Engine B are completely isolated."""

import ast
from pathlib import Path


def _collect_imports(directory: Path) -> set[str]:
    imported: set[str] = set()
    for py_file in directory.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
    return imported


def test_engine_a_does_not_import_engine_b() -> None:
    imports = _collect_imports(Path("src/watchtower/engines/engine_a"))
    forbidden = [m for m in imports if "engine_b" in m]
    assert forbidden == [], f"Engine A must not import Engine B: {forbidden}"


def test_engine_b_does_not_import_engine_a() -> None:
    imports = _collect_imports(Path("src/watchtower/engines/engine_b"))
    forbidden = [m for m in imports if "engine_a" in m]
    assert forbidden == [], f"Engine B must not import Engine A: {forbidden}"
