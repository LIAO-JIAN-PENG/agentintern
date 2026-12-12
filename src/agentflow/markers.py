from __future__ import annotations

import re

PREFIX = "<!-- agentflow:"
BLOCKED = re.compile(r"<!-- agentflow:blocked category=(\S+?) -->")
REWORK = re.compile(r"<!-- agentflow:rework")
AGENT_REPORT = re.compile(r"<!-- agentflow:(blocked|verify|classify)[^>]*-->")


def marker(event: str, **attrs: str) -> str:
    fields = "".join(f" {k}={v}" for k, v in attrs.items())
    return f"{PREFIX}{event}{fields} -->"


def has_any(text: str) -> bool:
    return PREFIX in text
