from pathlib import Path

import pytest

from agentintern import config

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "docs" / "GLOSSARY.md", ROOT / "docs" / "zh-tw" / "GLOSSARY.md"]
TERMS = ["classify", "routine", "complex", "risk", "dispatch", "auto-dispatch", "verify report", "blocked report",
         "accept", "rework", "takeover", "handoff", "WIP", "gate", "do-not-touch", "claim", "hole"]


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.parent.name)
def test_defines_every_term(path):
    text = path.read_text(encoding="utf-8").lower()
    assert [t for t in TERMS if t.lower() not in text] == []


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.parent.name)
def test_lists_every_default_label(path):
    text = path.read_text(encoding="utf-8")
    labels = [v for k, v in config.DEFAULTS["labels"].items() if k != "blocked_prefix"]
    labels.append(config.DEFAULTS["labels"]["blocked_prefix"] + "<category>")
    assert [label for label in labels if f"`{label}`" not in text] == []
