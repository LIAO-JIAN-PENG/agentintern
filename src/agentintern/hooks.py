from __future__ import annotations

import json
import os
import re
import sys

from . import audit_log, claims, reports
from .config import Config


def _summ(tool_input: dict) -> dict:
    keep = {}
    for k in ("command", "file_path", "path", "pattern", "url", "description"):
        if k in tool_input:
            v = str(tool_input[k])
            keep[k] = v if len(v) <= 500 else v[:500] + "…"
    return keep


_LIST_OPERATOR = re.compile(r"&&|\|\||;|\n")


# why: pipes are not split so rules like `curl … | sh` still match; quotes, $(…) and (…) stay whole so a denied
# why: command cannot hide from its rule behind an operator nested inside them.
def _pipelines(cmd: str) -> list[str]:
    pieces, start, depth, quote, i = [], 0, 0, "", 0
    while i < len(cmd):
        c = cmd[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 1
            elif c == quote:
                quote = ""
        elif c == "\\":
            i += 1
        elif c in "'\"`":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth = max(depth - 1, 0)
        elif depth == 0 and (op := _LIST_OPERATOR.match(cmd, i)):
            pieces.append(cmd[start:i])
            start = op.end()
            i = start
            continue
        i += 1
    pieces.append(cmd[start:])
    return [p for p in pieces if p.strip()]


def _denied_by(cmd: str, rules: list[str]) -> str | None:
    return next((rule for rule in rules for part in _pipelines(cmd) if re.search(rule, part)), None)


_CLI = r"(?:\bagentintern|\$AI)"
_CLAIM_GUARDED = (
    (re.compile(r"\bgh\s+pr\s+merge\s+(?:-\S+\s+)*#?(\d+)"), "pr"),
    (re.compile(_CLI + r"\s+review\s+(?:accept|rework)\s+#?(\d+)"), "issue"),
    (re.compile(_CLI + r"\s+task\s+(?:pull|dispatch)\s+#?(\d+)"), "issue"),
)


# why: only sessions that declare AGENTINTERN_SESSION (local operator sessions) are guarded; remote agents and CI never
# why: hold claims. An unreadable claims store fails open so a broken checkout cannot wedge every command.
def _unclaimed(cmd: str, cfg: Config) -> str | None:
    session = os.environ.get("AGENTINTERN_SESSION")
    if not session:
        return None
    try:
        held = {(c.kind, c.number): c for c in claims.active(cfg.root)}
    except RuntimeError:
        return None
    for part in _pipelines(cmd):
        for pattern, kind in _CLAIM_GUARDED:
            m = pattern.search(part)
            if not m:
                continue
            c = held.get((kind, m.group(1)))
            if c is None:
                return f"{kind} #{m.group(1)} is not claimed; run `agentintern claim {kind} {m.group(1)}` first"
            if c.session != session:
                item = f"{kind} {m.group(1)}"
                return (f"{c.describe()}, but this Claude Code was started with AGENTINTERN_SESSION={session}; "
                        f"pick another item, unless you made that claim yourself in this conversation: then run "
                        f"`agentintern release {item} --session {c.session}` and `agentintern claim {item}`")
    return None


def _deny(reason: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def pre_tool_use(event: dict, cfg: Config) -> dict | None:
    tool = event.get("tool_name", "")
    tin = event.get("tool_input") or {}
    denied = unclaimed = None
    if tool == "Bash":
        command = str(tin.get("command", ""))
        denied = _denied_by(command, cfg["policy"]["deny_bash"])
        unclaimed = None if denied else _unclaimed(command, cfg)
    audit_log.append(cfg.path("audit_log"), {
        "event": "pre_tool_use",
        "session": event.get("session_id", ""),
        "actor": os.environ.get("AGENTINTERN_ACTOR", "agent"),
        "task": os.environ.get("AGENTINTERN_TASK", ""),
        "tool": tool,
        "input": _summ(tin),
        "decision": "deny" if denied or unclaimed else "allow",
        **({"rule": denied} if denied else {"rule": "claim"} if unclaimed else {}),
    })
    if denied:
        return _deny(f"agentintern policy denied this command (rule: {denied}). "
                     "If it is truly needed, raise it in a blocked report under the \"permission\" category.")
    if unclaimed:
        return _deny(f"claim required: {unclaimed}")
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
