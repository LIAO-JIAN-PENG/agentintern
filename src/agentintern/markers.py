from __future__ import annotations

import re

PREFIX = "<!-- agentintern:"
BLOCKED = re.compile(r"<!-- agentintern:blocked category=(\S+?) -->")
REWORK = re.compile(r"<!-- agentintern:rework")
CI_RETRY = re.compile(r"<!-- agentintern:ci-retry\b")
ACCEPT = re.compile(r"<!-- agentintern:accept\b")
VERIFY = re.compile(r"<!-- agentintern:verify\b")
ROUTINE_CLASSIFY = re.compile(r"<!-- agentintern:classify verdict=routine\b")
PULL = re.compile(r"<!-- agentintern:pull\b")
HANDOFF = re.compile(r"<!-- agentintern:handoff\b")
COMPLEX_CLASSIFY = re.compile(r"<!-- agentintern:classify verdict=complex[^>]*-->")
CLASSIFY = re.compile(r"<!-- agentintern:classify[^>]*-->")
USAGE = re.compile(r"<!-- agentintern:usage((?: \w+=\S*)*) -->")
AGENT_REPORT = re.compile(r"<!-- agentintern:(blocked|verify|classify)[^>]*-->")


def marker(event: str, **attrs: str) -> str:
    fields = "".join(f" {k}={v}" for k, v in attrs.items())
    return f"{PREFIX}{event}{fields} -->"


def hole_marker(source: str, category: str) -> str:
    return marker("hole", source=source, category=category)


def has_any(text: str) -> bool:
    return PREFIX in text


def has_dispatch_signal(text: str) -> bool:
    return has_any(COMPLEX_CLASSIFY.sub("", text))


def parse_usage(text: str) -> dict[str, str] | None:
    found = USAGE.search(text)
    if not found:
        return None
    return dict(pair.split("=", 1) for pair in found.group(1).split())
