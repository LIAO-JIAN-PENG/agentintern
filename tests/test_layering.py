import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "src/agentintern"
ALM_IMPLEMENTATIONS = {"agentintern.alm.github", "agentintern.alm.local", "agentintern.alm.base"}


def _module_name(path: Path) -> str:
    parts = path.relative_to(PKG.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(path: Path) -> set[str]:
    mod = _module_name(path)
    package = mod if path.name == "__init__.py" else mod.rsplit(".", 1)[0]
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = package.split(".")
            base = base[: len(base) - node.level + 1] if node.level else []
            target = ".".join(base + ([node.module] if node.module else []))
            found.add(target)
            found |= {f"{target}.{a.name}" for a in node.names}
    return found


def _sources(exclude: str) -> list[Path]:
    return [p for p in PKG.rglob("*.py") if exclude not in p.relative_to(PKG).parts]


def test_only_cli_depends_on_cli():
    offenders = [str(p.relative_to(PKG)) for p in _sources("cli") if any(i.startswith("agentintern.cli") for i in _imports(p))]
    assert not offenders


def test_alm_implementations_are_reached_only_through_the_alm_package():
    offenders = [str(p.relative_to(PKG)) for p in _sources("alm") if _imports(p) & ALM_IMPLEMENTATIONS]
    assert not offenders


def test_comment_markers_are_written_only_by_markers_module():
    offenders = [str(p.relative_to(PKG)) for p in PKG.rglob("*.py")
                 if p.name != "markers.py" and "<!-- agentintern:" in p.read_text(encoding="utf-8")]
    assert not offenders
