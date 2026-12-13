import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("docs_sync", ROOT / "scripts" / "docs_sync.py")
docs_sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(docs_sync)


def _pair(root: Path, english: str, translated: str | None) -> Path:
    (root / "docs").mkdir(exist_ok=True)
    source = root / "docs" / "GUIDE.md"
    source.write_text(english, encoding="utf-8")
    if translated is not None:
        docs_sync.translation_of(source).write_text(translated, encoding="utf-8")
    return source


def test_repo_docs_are_in_sync():
    assert docs_sync.problems(ROOT) == []


def test_a_stamped_translation_passes(tmp_path):
    docs_sync.stamp(_pair(tmp_path, "# Guide\n\nHello\n", "# 指南\n\n你好\n"))
    assert docs_sync.problems(tmp_path) == []


def test_stamping_twice_keeps_one_stamp(tmp_path):
    source = _pair(tmp_path, "# Guide\n", "# 指南\n")
    docs_sync.stamp(source)
    docs_sync.stamp(source)
    assert docs_sync.translation_of(source).read_text(encoding="utf-8").count("translated-from") == 1


def test_editing_english_without_the_translation_fails(tmp_path):
    source = _pair(tmp_path, "# Guide\n\nHello\n", "# 指南\n\n你好\n")
    docs_sync.stamp(source)
    source.write_text("# Guide\n\nHello again\n", encoding="utf-8")
    assert "out of date" in docs_sync.problems(tmp_path)[0]


@pytest.mark.parametrize("translated, expected", [
    (None, "missing translation"),
    ("# 指南\n", "out of date"),
])
def test_missing_or_unstamped_translation_fails(tmp_path, translated, expected):
    _pair(tmp_path, "# Guide\n", translated)
    assert expected in docs_sync.problems(tmp_path)[0]


def test_a_translation_missing_a_section_cannot_be_stamped(tmp_path):
    source = _pair(tmp_path, "# Guide\n\n## More\n", "# 指南\n")
    with pytest.raises(ValueError, match="headings"):
        docs_sync.stamp(source)


def test_headings_inside_code_blocks_are_ignored(tmp_path):
    docs_sync.stamp(_pair(tmp_path, "# Guide\n```bash\n# one\n# two\n```\n", "# 指南\n```bash\n# 一\n```\n"))
    assert docs_sync.problems(tmp_path) == []


def test_a_translation_without_english_source_fails(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "OLD.zh-TW.md").write_text("# 舊\n", encoding="utf-8")
    assert "no English source" in docs_sync.problems(tmp_path)[0]
