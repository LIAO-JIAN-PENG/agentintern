from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .model import AuditResult

SKILL = Path(__file__).resolve().parents[3] / "plugin/skills/readiness-audit/SKILL.md"
ALLOWED_TOOLS = "Read,Grep,Glob,Bash(git *)"


def prompt(static: AuditResult) -> str:
    return ("Audit this repo following the readiness-audit skill. The static check results are below; "
            "fill in the parts that need actually running things and judgment:\n\n" + static.to_json())


def run_with_claude(static: AuditResult) -> int | None:
    if not shutil.which("claude"):
        return None
    return subprocess.call(["claude", "-p", prompt(static), "--allowedTools", ALLOWED_TOOLS])
