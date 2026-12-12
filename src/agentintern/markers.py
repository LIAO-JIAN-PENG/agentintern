from __future__ import annotations

import re

PREFIX = "<!-- agentintern:"
BLOCKED = re.compile(r"<!-- agentintern:blocked category=(\S+?) -->")
REWORK = re.compile(r"<!-- agentintern:rework")
AGENT_REPORT = re.compile(r"<!-- agentintern:(blocked|verify|classify)[^>]*-->")


def marker(event: str, **attrs: str) -> str:
    fields = "".join(f" {k}={v}" for k, v in attrs.items())
    return f"{PREFIX}{event}{fields} -->"


def has_any(text: str) -> bool:
    return PREFIX in text
