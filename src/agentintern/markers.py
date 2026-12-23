from __future__ import annotations

import re

from .alm import Comment, Source

PREFIX = "<!-- agentintern:"
TEXT_LIMIT = 800
KIND = re.compile(r"<!-- agentintern:([a-z-]+)")
BLOCKED = re.compile(r"<!-- agentintern:blocked category=(\S+?) -->")
REWORK = re.compile(r"<!-- agentintern:rework")
CI_RETRY = re.compile(r"<!-- agentintern:ci-retry\b")
ACCEPT = re.compile(r"<!-- agentintern:accept\b")
VERIFY = re.compile(r"<!-- agentintern:verify\b")
ROUTINE_CLASSIFY = re.compile(r"<!-- agentintern:classify verdict=routine\b")
PULL = re.compile(r"<!-- agentintern:pull\b")
HANDOFF = re.compile(r"<!-- agentintern:handoff\b")
CLASSIFY = re.compile(r"<!-- agentintern:classify[^>]*-->")
USAGE = re.compile(r"<!-- agentintern:usage((?: \w+=\S*)*) -->")
AGENT_REPORT = re.compile(r"<!-- agentintern:(blocked|verify|classify)[^>]*-->")


_MEMBERS: frozenset[Source] = frozenset({"member"})
_AUTOMATION: frozenset[Source] = _MEMBERS | {"workflow"}
TRUSTED_SOURCES: dict[str, frozenset[Source]] = {
    "accept": _MEMBERS,
    "rework": _MEMBERS,
    "pull": _MEMBERS,
    "handoff": _MEMBERS,
    "intervention": _MEMBERS,
    "verify": _MEMBERS | {"agent"},
    "blocked": _AUTOMATION | {"agent"},
}


def trusted(kind: str, comment: Comment) -> bool:
    return comment.source in TRUSTED_SOURCES.get(kind, _AUTOMATION)


def find(pattern: re.Pattern[str], comment: Comment) -> re.Match[str] | None:
    return next((m for m in pattern.finditer(comment.body) if trusted(KIND.match(m[0])[1], comment)), None)


def inert(value: object) -> str:
    text = " ".join(str(value or "").split())
    for raw, safe in (("\\", "\\\\"), ("[", "\\["), ("]", "\\]"), ("<", "<\u200b"), ("@", "@\u200b"), ("#", "#\u200b")):
        text = text.replace(raw, safe)
    return text[:TEXT_LIMIT] + "…" if len(text) > TEXT_LIMIT else text


def marker(event: str, **attrs: str) -> str:
    fields = "".join(f" {k}={v}" for k, v in attrs.items())
    return f"{PREFIX}{event}{fields} -->"


def hole_marker(source: str, category: str) -> str:
    return marker("hole", source=source, category=category)


def has_any(text: str) -> bool:
    return PREFIX in text


def has_dispatch_signal(comment: Comment) -> bool:
    return any(kind != "classify" and trusted(kind, comment) for kind in KIND.findall(comment.body))


def untrusted_markers(comment: Comment) -> int:
    return sum(not trusted(kind, comment) for kind in KIND.findall(comment.body))


def parse_usage(text: str) -> dict[str, str] | None:
    found = USAGE.search(text)
    if not found:
        return None
    return dict(pair.split("=", 1) for pair in found.group(1).split())
