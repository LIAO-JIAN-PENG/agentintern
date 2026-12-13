import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("docs_sync", ROOT / "scripts" / "docs_sync.py")
docs_sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(docs_sync)

EN = "# Guide\n\n[繁體中文](zh-tw/GUIDE.md)\n"
ZH = "# 指南\n\n[English](../GUIDE.md)\n"


def _pair(root: Path, english: str = "", translated: str | None = "", name: str = "GUIDE.md") -> Path:
    (root / "docs" / "zh-tw").mkdir(parents=True, exist_ok=True)
    source = root / "docs" / name
    source.write_text(EN.replace("GUIDE.md", name) + english, encoding="utf-8")
    if translated is not None:
        docs_sync.translation_of(root, source).write_text(ZH.replace("GUIDE.md", name) + translated, encoding="utf-8")
    return source


def _stamped(root: Path, english: str = "", translated: str = "", name: str = "GUIDE.md") -> Path:
    source = _pair(root, english, translated, name)
    docs_sync.stamp(root, source)
    return source


def test_repo_docs_are_in_sync():
    assert docs_sync.problems(ROOT) == []


def test_the_translation_tree_mirrors_the_repo(tmp_path):
    mirrored = {name: docs_sync.translation_of(tmp_path, tmp_path / name).relative_to(tmp_path).as_posix()
                for name in ("README.md", "docs/GUIDE.md", "evals/README.md")}
    assert mirrored == {"README.md": "docs/zh-tw/README.md", "docs/GUIDE.md": "docs/zh-tw/GUIDE.md",
                        "evals/README.md": "docs/zh-tw/evals/README.md"}


def test_a_stamped_translation_passes(tmp_path):
    _stamped(tmp_path, "\nHello\n", "\n你好\n")
    assert docs_sync.problems(tmp_path) == []


def test_stamping_twice_keeps_one_stamp(tmp_path):
    source = _stamped(tmp_path)
    docs_sync.stamp(tmp_path, source)
    assert docs_sync.translation_of(tmp_path, source).read_text(encoding="utf-8").count("translated-from") == 1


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
        docs_sync.stamp(tmp_path, source)


def test_headings_inside_code_blocks_are_ignored(tmp_path):
    _stamped(tmp_path, "```bash\n# one\n# two\n```\n", "```bash\n# 一\n```\n")
    assert docs_sync.problems(tmp_path) == []


@pytest.mark.parametrize("link, expected", [
    ("gone.md", "broken link gone.md"),
    ("../OTHER.md", "links to the English ../OTHER.md"),
])
def test_bad_links_in_a_translation_fail(tmp_path, link, expected):
    _stamped(tmp_path, name="OTHER.md")
    _stamped(tmp_path, translated=f"\n[more]({link})\n")
    assert any(expected in p for p in docs_sync.problems(tmp_path))


def test_a_pair_without_a_language_switcher_fails(tmp_path):
    source = _pair(tmp_path)
    source.write_text("# Guide\n", encoding="utf-8")
    docs_sync.stamp(tmp_path, source)
    assert "no link to zh-tw/GUIDE.md" in docs_sync.problems(tmp_path)[0]


@pytest.mark.parametrize("stray, expected", [
    ("docs/zh-tw/OLD.md", "no English source"),
    ("docs/OLD.zh-TW.md", "belong in docs/zh-tw/"),
    ("zh-tw/README.md", "belong in docs/zh-tw/"),
    ("evals/zh-tw/README.md", "belong in docs/zh-tw/"),
])
def test_stray_translations_fail(tmp_path, stray, expected):
    (tmp_path / stray).parent.mkdir(parents=True)
    (tmp_path / stray).write_text("# 舊\n", encoding="utf-8")
    assert any(expected in p for p in docs_sync.problems(tmp_path))
