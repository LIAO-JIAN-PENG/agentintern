from __future__ import annotations

from .. import audit
from ..audit import agent, evidence
from ..premises import STAGES, stage_index
from .output import err, out


def repo_stage(cfg, override: str | None) -> str:
    return override or audit.run(cfg).stage


def cmd_audit(a, cfg):
    if a.agent:
        rc = agent.run_with_claude(audit.run(cfg))
        if rc is None:
            out(f"claude CLI not found. Run manually: claude -p '<prompt>', skill at: {agent.SKILL}")
            return 2
        return rc
    r = audit.run(cfg, warn_blocks_stage=a.strict, evidence=evidence.gh_runner if a.evidence else None)
    out(r.to_json() if a.json else r.to_markdown())
    if a.min_stage and stage_index(r.stage) < stage_index(a.min_stage):
        err(f"\n✖ stage {r.stage} is below the required {a.min_stage}")
        return 1
    return 0


def register(sub) -> None:
    s = sub.add_parser("audit", help="audit the six premises and rate the repo S0–S5")
    s.add_argument("--json", action="store_true")
    s.add_argument("--strict", action="store_true", help="treat ⚠️ as ❌")
    s.add_argument("--min-stage", choices=STAGES, help="exit 1 when below this stage (CI gate)")
    s.add_argument("--evidence", action="store_true", help="look up recent CI runs with gh and attach them as evidence")
    s.add_argument("--agent", action="store_true", help="let Claude Code fill in the judgment calls (needs the claude CLI)")
    s.set_defaults(fn=cmd_audit)
