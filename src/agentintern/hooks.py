from __future__ import annotations

import json
import os
import re
import sys

from . import audit_log, reports
from .config import Config


def _summ(tool_input: dict) -> dict:
    keep = {}
    for k in ("command", "file_path", "path", "pattern", "url", "description"):
        if k in tool_input:
            v = str(tool_input[k])
            keep[k] = v if len(v) <= 500 else v[:500] + "…"
    return keep


def pre_tool_use(event: dict, cfg: Config) -> dict | None:
    tool = event.get("tool_name", "")
    tin = event.get("tool_input") or {}
    denied = None
    if tool == "Bash":
        cmd = str(tin.get("command", ""))
        for pat in cfg["policy"]["deny_bash"]:
            if re.search(pat, cmd):
                denied = pat
                break
    audit_log.append(cfg.path("audit_log"), {
        "event": "pre_tool_use",
        "session": event.get("session_id", ""),
        "actor": os.environ.get("AGENTINTERN_ACTOR", "agent"),
        "task": os.environ.get("AGENTINTERN_TASK", ""),
        "tool": tool,
        "input": _summ(tin),
        "decision": "deny" if denied else "allow",
        **({"rule": denied} if denied else {}),
    })
    if denied:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"agentintern policy denied this command (rule: {denied}). "
                                            "If it is truly needed, raise it in a blocked report under the \"permission\" category.",
            }
        }
    return None


def stop(event: dict, cfg: Config) -> dict | None:
    if os.environ.get("AGENTINTERN_REQUIRE_REPORT") != "1":
        return None
    rdir = cfg.path("reports_dir")
    files = reports.find_reports(rdir)
    problems: list[str] = []
    if not files:
        problems.append(f"no report in {rdir.relative_to(cfg.root)}/")
    for f in files:
        try:
            reports.load(f)
            audit_log.append(cfg.path("audit_log"), {"event": "stop", "report": f.name, "valid": True})
            return None
        except reports.ReportError as e:
            problems += [f"{f.name}: {p}" for p in e.problems]

    audit_log.append(cfg.path("audit_log"), {"event": "stop", "valid": False, "problems": problems[:20]})
    if event.get("stop_hook_active"):
        return None  # why: already reminded once; avoids an infinite loop, and the CI report gate still blocks
    return {
        "decision": "block",
        "reason": (
            "You must deliver a report before stopping (saying \"I can't\" is not enough):\n"
            f"- Done → write a verify report {rdir.name}/verify.json\n"
            f"- Can't finish → write a blocked report {rdir.name}/blocked.json (category must be one of the six premises)\n"
            "See skills verify-report / blocked-report for the format. Current problems:\n- " + "\n- ".join(problems)
        ),
    }


HANDLERS = {"pre-tool-use": pre_tool_use, "stop": stop}


def main(name: str, cfg: Config) -> int:
    raw = sys.stdin.read()
    try:
        event = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        event = {}
    out = HANDLERS[name](event, cfg)
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0
