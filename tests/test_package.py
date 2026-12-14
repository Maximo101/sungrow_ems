"""Package hygiene: keep stray downloads and test files out of the integration."""

from __future__ import annotations

from pathlib import Path

COMPONENT = Path(__file__).parent.parent / "custom_components" / "sungrow_ems"

_ALLOWED_TOP_FILES = frozenset({"manifest.json", "services.yaml", "strings.json"})
_ALLOWED_DIRS = frozenset({"brand", "frontend", "translations"})


def _is_test_module(name: str) -> bool:
    stem = name.removesuffix(".py")
    return name == "conftest.py" or stem.startswith("test_") or stem.endswith("_test")


def _is_allowed_file(rel: Path) -> bool:
    parts = rel.parts
    if len(parts) == 1:
        name = parts[0]
        if name in _ALLOWED_TOP_FILES:
            return True
        return rel.suffix == ".py" and not _is_test_module(name)
    if len(parts) == 2:
        folder, _ = parts
        if folder == "translations":
            return rel.suffix == ".json"
        if folder == "brand":
            return rel.suffix == ".png"
        if folder == "frontend":
            return rel.suffix == ".js"
    return False


def test_component_contains_only_source_files() -> None:
    """Fail if test files or other non-source files appear in the component."""
    unexpected: list[str] = []
    for path in sorted(COMPONENT.rglob("*")):
        rel = path.relative_to(COMPONENT)
        if "__pycache__" in rel.parts:
            continue
        if path.is_dir():
            if len(rel.parts) != 1 or rel.name not in _ALLOWED_DIRS:
                unexpected.append(f"{rel.as_posix()}/")
            continue
        if not _is_allowed_file(rel):
            unexpected.append(rel.as_posix())
    assert not unexpected, f"Unexpected files in {COMPONENT.name}/: {unexpected}"
