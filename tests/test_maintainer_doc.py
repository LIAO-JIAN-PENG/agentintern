from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "docs" / "MAINTAINER.md", ROOT / "docs" / "zh-tw" / "MAINTAINER.md"]


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.parent.name)
@pytest.mark.parametrize("term", ["git worktree add", "git worktree add --detach", "wip_limit", "auto_risk"])
def test_maintainer_doc_mentions(doc, term):
    assert term in doc.read_text(encoding="utf-8")


@pytest.mark.parametrize("readme", [ROOT / "README.md", ROOT / "docs" / "zh-tw" / "README.md"], ids=["en", "zh"])
def test_readme_links_maintainer_guide(readme):
    assert "MAINTAINER.md" in readme.read_text(encoding="utf-8")
