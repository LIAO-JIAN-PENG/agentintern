from __future__ import annotations

import argparse
from pathlib import Path

from .. import __version__, config
from . import admin, audit, auto_dispatch, claims, classify, init, metrics, report, review, task
from . import eval as eval_cmd
from .output import err

COMMANDS = (init, audit, auto_dispatch, classify, report, review, task, claims, metrics, admin, eval_cmd)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agentintern", description="An environment toolkit that gives teams a reason to trust coding agents")
    p.add_argument("--version", action="version", version=f"agentintern {__version__}")
    p.add_argument("-C", dest="root", help="repo root (default: search upward from the current directory)")
    p.add_argument("--language", help="language of reports and ALM comments (en | zh-TW); "
                                      "overrides AGENTINTERN_LANGUAGE and [project] language")
    sub = p.add_subparsers(dest="cmd", required=True)
    for command in COMMANDS:
        command.register(sub)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        cfg = config.load(Path(a.root) if a.root else None, language=a.language)
        return a.fn(a, cfg) or 0
    except (RuntimeError, FileNotFoundError, ValueError, KeyError) as e:
        err(f"✖ {e}")
        return 1
