import ast
import io
import tokenize
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
ALLOWED_PREFIXES = ("# why:", "# noqa", "# type:", "# pragma:")


def _sources() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def _disallowed_comments(source: str) -> list[tuple[int, str]]:
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    return [
        (tok.start[0], tok.string)
        for tok in tokens
        if tok.type == tokenize.COMMENT and not tok.string.startswith(ALLOWED_PREFIXES)
    ]


def _comments(path: Path) -> list[str]:
    found = _disallowed_comments(path.read_text(encoding="utf-8"))
    return [f"{path.relative_to(SRC)}:{line}: {text}" for line, text in found]


def _docstrings(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    owners = [tree, *(n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))]
    return [
        f"{path.relative_to(SRC)}:{getattr(node, 'lineno', 1)}: docstring"
        for node in owners
        if ast.get_docstring(node) is not None
    ]


def test_sources_found():
    assert _sources()


def test_no_comments_in_src():
    found = [c for p in _sources() for c in _comments(p)]
    assert not found, "code is docs — remove these comments or mark a real why with '# why:':\n" + "\n".join(found)


def test_no_docstrings_in_src():
    found = [d for p in _sources() for d in _docstrings(p)]
    assert not found, "code is docs — express intent through names and tests:\n" + "\n".join(found)


def test_why_marker_is_allowed_and_hash_in_strings_is_ignored():
    source = 'x = 1  # why: upstream API returns strings\ny = "# not a comment"  # explains y\n'
    assert _disallowed_comments(source) == [(2, "# explains y")]
