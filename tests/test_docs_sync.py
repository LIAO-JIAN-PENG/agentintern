import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("docs_sync", ROOT / "scripts" / "docs_sync.py")
docs_sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(docs_sync)


EN = "# Guide\n\n[繁體中文](zh-tw/GUIDE.md)\n"
ZH = "# 指南\n\n[English](../GUIDE.md)\n"


def _pair(root: Path, english: str = "", translated: str | None = "") -> Path:
    (root / "docs" / "zh-tw").mkdir(parents=True, exist_ok=True)
    source = root / "docs" / "GUIDE.md"
    source.write_text(EN + english, encoding="utf-8")
    if translated is not None:
        docs_sync.translation_of(source).write_text(ZH + translated, encoding="utf-8")
    return source


def _stamped(root: Path, english: str = "", translated: str = "") -> Path:
    source = _pair(root, english, translated)
    docs_sync.stamp(source)
    return source


def test_repo_docs_are_in_sync():
    assert docs_sync.problems(ROOT) == []


def test_a_stamped_translation_passes(tmp_path):
    _stamped(tmp_path, "\nHello\n", "\n你好\n")
    assert docs_sync.problems(tmp_path) == []


def test_stamping_twice_keeps_one_stamp(tmp_path):
    source = _stamped(tmp_path)
    docs_sync.stamp(source)
    assert docs_sync.translation_of(source).read_text(encoding="utf-8").count("translated-from") == 1


def test_editing_english_without_the_translation_fails(tmp_path):
    source = _stamped(tmp_path, "\nHello\n", "\n你好\n")
    source.write_text(EN + "\nHello again\n", encoding="utf-8")
    assert "out of date" in docs_sync.problems(tmp_path)[0]


@pytest.mark.parametrize("translated, expected", [
    (None, "missing translation"),
    ("", "out of date"),
])
def test_missing_or_unstamped_translation_fails(tmp_path, translated, expected):
    _pair(tmp_path, translated=translated)
    assert expected in docs_sync.problems(tmp_path)[0]


def test_a_translation_missing_a_section_cannot_be_stamped(tmp_path):
    source = _pair(tmp_path, "\n## More\n")
    with pytest.raises(ValueError, match="headings"):
        docs_sync.stamp(source)


def test_headings_inside_code_blocks_are_ignored(tmp_path):
    _stamped(tmp_path, "```bash\n# one\n# two\n```\n", "```bash\n# 一\n```\n")
    assert docs_sync.problems(tmp_path) == []


@pytest.mark.parametrize("translated, expected", [
    ("\n[more](gone.md)\n", "broken link gone.md"),
    ("\n[more](../OTHER.md)\n", "links to the English ../OTHER.md"),
])
def test_bad_links_in_a_translation_fail(tmp_path, translated, expected):
    _stamped(tmp_path)
    other = tmp_path / "docs" / "OTHER.md"
    other.write_text("[繁體中文](zh-tw/OTHER.md)\n", encoding="utf-8")
    docs_sync.translation_of(other).write_text("[English](../OTHER.md)\n", encoding="utf-8")
    docs_sync.stamp(other)
    _stamped(tmp_path, translated=translated)
    assert any(expected in p for p in docs_sync.problems(tmp_path))


def test_a_pair_without_a_language_switcher_fails(tmp_path):
    source = _pair(tmp_path)
    source.write_text("# Guide\n", encoding="utf-8")
    docs_sync.stamp(source)
    assert "no link to zh-tw/GUIDE.md" in docs_sync.problems(tmp_path)[0]


@pytest.mark.parametrize("orphan, expected", [
    ("docs/zh-tw/OLD.md", "no English source"),
    ("docs/OLD.zh-TW.md", "belongs in zh-tw/"),
])
def test_stray_translations_fail(tmp_path, orphan, expected):
    (tmp_path / orphan).parent.mkdir(parents=True)
    (tmp_path / orphan).write_text("# 舊\n", encoding="utf-8")
    assert any(expected in p for p in docs_sync.problems(tmp_path))
