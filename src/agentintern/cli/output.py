from __future__ import annotations

import os
import sys


def out(text: str) -> None:
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def err(text: str) -> None:
    sys.stderr.write(text if text.endswith("\n") else text + "\n")


def me() -> str:
    return os.environ.get("AGENTINTERN_ME") or os.environ.get("GITHUB_ACTOR") or os.environ.get("USER", "me")
