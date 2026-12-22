from __future__ import annotations

from dataclasses import dataclass, field

from . import workflow
from .alm import ALM
from .classify import classify
from .config import Config

WIP_LABELS = ("in_progress", "human", "ready")
WORKFLOW_LABELS = ("ready", "in_progress", "review", "blocked", "human", "rejected", "accepted")


@dataclass
class Skip:
    task_id: str
    title: str
    reason_key: str
    params: dict = field(default_factory=dict)


@dataclass
class Failure:
    task_id: str
    title: str
    error: str


@dataclass
class Plan:
    picks: list[tuple[str, str, str]] = field(default_factory=list)
    skipped: list[Skip] = field(default_factory=list)
    failed: list[Failure] = field(default_factory=list)


def plan(alm: ALM, cfg: Config, stage: str) -> Plan:
    allowed = cfg["dispatch"]["auto_risk"]
    limit = cfg["dispatch"]["wip_limit"]
    wip_labels = {cfg.labels[k] for k in WIP_LABELS}
    workflow_labels = {cfg.labels[k] for k in WORKFLOW_LABELS}
    tasks = alm.list(state="open")
    wip = sum(1 for t in tasks if wip_labels & set(t.labels))
    candidates = sorted((t for t in tasks if not workflow_labels & set(t.labels)),
                        key=lambda t: (t.milestone == "", t.milestone, int(t.id)))
    result = Plan()
    for t in candidates:
        if cfg.labels["hold"] in t.labels:
            result.skipped.append(Skip(t.id, t.title, "auto_dispatch.skip.hold"))
            continue
        verdict = classify(t.body, stage, cfg["risk"]["high_paths"], language=cfg.language)
        if verdict.verdict != "routine":
            result.skipped.append(Skip(t.id, t.title, "auto_dispatch.skip.not_routine"))
        elif verdict.risk not in allowed:
            result.skipped.append(Skip(t.id, t.title, "auto_dispatch.skip.risk", {"risk": verdict.risk}))
        elif not alm.opened_by_member(t.id):
            result.skipped.append(Skip(t.id, t.title, "auto_dispatch.skip.external_author"))
        elif work := alm.open_work(t.id):
            result.skipped.append(Skip(t.id, t.title, f"auto_dispatch.skip.{work}"))
        elif wip >= limit:
            result.skipped.append(Skip(t.id, t.title, "auto_dispatch.skip.wip_full", {"wip": wip, "limit": limit}))
        else:
            result.picks.append((t.id, t.title, verdict.risk))
            wip += 1
    return result


def dispatch(alm: ALM, cfg: Config, stage: str, dry_run: bool = False) -> Plan:
    result = plan(alm, cfg, stage)
    if not dry_run:
        dispatched = []
        for pick in result.picks:
            task_id, title, risk = pick
            try:
                workflow.auto_dispatch(alm, cfg.labels, task_id, risk, cfg.language)
            except Exception as e:
                result.failed.append(Failure(task_id, title, str(e)))
            else:
                dispatched.append(pick)
        result.picks = dispatched
    return result
