from __future__ import annotations

from .. import i18n
from ..config import Config
from ..premises import STAGES
from . import evidence as evidence_source
from .checks import CHECKS
from .model import PASS, WARN, AuditResult, Check


def run(
    cfg: Config,
    warn_blocks_stage: bool = False,
    evidence: evidence_source.Runner | None = None,
) -> AuditResult:
    root = cfg.root
    checks: list[Check] = []
    for cid, prem, stage, fn in CHECKS:
        status, ev = fn(root, cfg)
        title = i18n.t(cfg.language, f"check.{cid}.title")
        hint = i18n.t(cfg.language, f"check.{cid}.hint")
        checks.append(Check(cid, prem, stage, title, status, ev, hint))

    if evidence is not None:
        evidence_source.apply(checks, cfg, evidence)

    def ok(c: Check) -> bool:
        return c.status == PASS or (c.status == WARN and not warn_blocks_stage)

    stage = "S0"
    for s in STAGES[1:]:
        required = [c for c in checks if c.required_for_stage == s]
        if all(ok(c) for c in required):
            stage = s
        else:
            break
    nxt = STAGES[min(STAGES.index(stage) + 1, len(STAGES) - 1)]
    blocking = [c for c in checks if c.required_for_stage == nxt and not ok(c)]
    weakest = sorted({c.premise.value for c in blocking})
    return AuditResult(root=str(root), stage=stage, weakest=weakest, checks=checks, language=cfg.language,
                       evidence_verified=evidence is not None)
