import re
from pathlib import Path

ADR_DIR = Path(__file__).resolve().parents[1] / "docs" / "adr"
ADR_FILE = re.compile(r"^(\d{4})-[a-z0-9-]+\.md$")


def _adrs() -> list[Path]:
    return sorted(p for p in ADR_DIR.glob("*.md") if ADR_FILE.match(p.name))


def test_adrs_found():
    assert _adrs()


def test_adr_numbers_are_unique_and_sequential():
    numbers = [int(ADR_FILE.match(p.name).group(1)) for p in _adrs()]
    assert numbers == list(range(1, len(numbers) + 1))


def test_every_adr_states_its_status():
    missing = [p.name for p in _adrs() if not re.search(r"(?m)^- Status: \S", p.read_text(encoding="utf-8"))]
    assert missing == []


def test_adrs_are_english_only():
    assert sorted(p.name for p in ADR_DIR.rglob("*.md") if ".zh-TW" in p.name or p.parent != ADR_DIR) == []


def test_the_index_lists_every_adr():
    index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    assert [p.name for p in _adrs() if f"]({p.name})" not in index] == []


def test_no_doc_links_to_a_removed_translation():
    root = ADR_DIR.parents[1]
    docs = [p for p in root.rglob("*.md") if ".venv" not in p.parts and ".agentintern" not in p.parts]
    assert [str(p.relative_to(root)) for p in docs if re.search(r"adr/\S*\.zh-TW\.md", p.read_text(encoding="utf-8"))] == []
