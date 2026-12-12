from __future__ import annotations

import json
import subprocess
from collections.abc import Callable

from .. import i18n
from ..config import Config
from .model import PASS, WARN, Check

Runner = Callable[[list[str]], str]

CI_WORKFLOW = "ci"
RECENT_RUNS = 5


def gh_runner(args: list[str]) -> str:
    p = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip())
    return p.stdout


def _recent_ci_runs(runner: Runner) -> list[dict]:
    raw = runner(["run", "list", "--workflow", CI_WORKFLOW, "--limit", str(RECENT_RUNS),
                  "--json", "conclusion,url,status"])
    return json.loads(raw)


def apply(checks: list[Check], cfg: Config, runner: Runner = gh_runner) -> None:
    say = lambda key, **kw: i18n.t(cfg.language, key, **kw)  # noqa: E731
    ci = next((c for c in checks if c.id == "verify.ci"), None)
    if ci is None:
        return
    try:
        runs = _recent_ci_runs(runner)
    except (RuntimeError, OSError, ValueError) as e:
        ci.evidence = f"{ci.evidence}; {say('evidence.ci.unavailable', error=e)}".lstrip("; ")
        return
    finished = [r for r in runs if r.get("conclusion")]
    if not finished:
        ci.evidence = f"{ci.evidence}; {say('evidence.ci.none')}".lstrip("; ")
        return
    latest = finished[0]
    ci.evidence = f"{ci.evidence}; {say('evidence.ci.latest', conclusion=latest['conclusion'], url=latest.get('url', ''))}".lstrip("; ")
    if len(finished) >= RECENT_RUNS and all(r["conclusion"] == "failure" for r in finished):
        ci.evidence += f"; {say('evidence.ci.all_failed', n=RECENT_RUNS)}"
        if ci.status == PASS:
            ci.status = WARN
