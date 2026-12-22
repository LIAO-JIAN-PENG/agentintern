from __future__ import annotations

from . import i18n, opinion, reports
from .alm import ALM, norm_id
from .markers import CI_RETRY, find, hole_marker, marker
from .premises import Premise

LABEL_COLORS = {
    "ready": "0E8A16", "in_progress": "FBCA04", "review": "1D76DB", "blocked": "D93F0B",
    "human": "5319E7", "hold": "BFD4F2", "rejected": "B60205", "accepted": "0E8A16",
    "risk_low": "C2E0C6", "risk_medium": "FEF2C0", "risk_high": "E99695",
}
RISK_LEVELS = ("low", "medium", "high")
BLOCKED_CATEGORY_COLOR = "F9D0C4"
STATE_PRECEDENCE = ("accepted", "hold", "blocked", "human", "in_progress", "review", "rework", "ready")
STATE_LABEL_KEY = {"rework": "rejected"}
FLOW_STATES = ("review", "blocked", "human", "in_progress", "rework", "ready", "hold", "untriaged",
               "accepted", "closed", "missing")


def label_colors(labels: dict) -> dict[str, str]:
    colors = {labels[key]: color for key, color in LABEL_COLORS.items()}
    colors.update({f"{labels['blocked_prefix']}{p.value}": BLOCKED_CATEGORY_COLOR for p in Premise})
    return colors


def flow_state(labels: dict, task_labels: list[str], task_state: str) -> str:
    present = set(task_labels)
    if task_state == "closed":
        return "accepted" if labels["accepted"] in present else "closed"
    for state in STATE_PRECEDENCE:
        if labels[STATE_LABEL_KEY.get(state, state)] in present:
            return state
    return "untriaged"


def set_risk(alm: ALM, labels: dict, task_id: str, risk: str) -> None:
    others = [labels[f"risk_{r}"] for r in RISK_LEVELS if r != risk]
    alm.remove_labels(task_id, others)
    alm.add_labels(task_id, [labels[f"risk_{risk}"]])


def open_hole(alm: ALM, task_id: str, category: str, stuck_at: str, tried: list[str], run_url: str,
              language: str = i18n.DEFAULT) -> str:
    source = norm_id(task_id)
    tag = hole_marker(source, category)
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(tried, 1)) or f"- {i18n.t(language, 'common.none')}"
    run = run_url or i18n.t(language, "common.none")
    details = i18n.t(language, "hole.details", source=source, stuck_at=stuck_at, tried=steps, run=run)
    for existing in alm.list(state="open"):
        if tag in existing.body and alm.author_source(existing.id) != "outsider":
            alm.comment(existing.id, details)
            return existing.id
    milestone = alm.get(source).milestone
    title = i18n.t(language, "hole.title", category=category, source=source)
    return alm.create(title, f"{i18n.t(language, 'hole.intro', category=category)}\n\n{details}\n\n{tag}\n",
                      milestone=milestone).id


def post_report(alm: ALM, labels: dict, task_id: str, data: dict, language: str = i18n.DEFAULT,
                run_url: str = "") -> str:
    tid = norm_id(task_id)
    alm.comment(tid, reports.render(data, language))
    alm.remove_labels(tid, [labels["in_progress"], labels["rejected"]])
    if data["kind"] == "blocked":
        alm.add_labels(tid, [labels["blocked"], f"{labels['blocked_prefix']}{data['category']}"])
        open_hole(alm, tid, data["category"], data["stuck_at"],
                  [f"{t['step']}: {t['result']}" for t in data["tried"]], run_url, language)
    else:
        alm.add_labels(tid, [labels["review"]])
    return tid


def fail_environment(alm: ALM, labels: dict, task_id: str, run_url: str, language: str = i18n.DEFAULT) -> bool:
    tid = norm_id(task_id)
    if labels["in_progress"] not in alm.get(tid).labels:
        return False
    alm.remove_labels(tid, [labels["in_progress"]])
    alm.add_labels(tid, [labels["blocked"], f"{labels['blocked_prefix']}{Premise.ENVIRONMENT.value}"])
    alm.comment(tid, f"{i18n.t(language, 'comment.run_failed', url=run_url)}\n"
                     f"{marker('blocked', category=Premise.ENVIRONMENT.value)}")
    open_hole(alm, tid, Premise.ENVIRONMENT.value, i18n.t(language, "comment.run_failed", url=run_url), [], run_url,
              language)
    return True


def retry_after_ci_failure(alm: ALM, labels: dict, task_id: str, run_url: str, ci_run: str, max_retries: int,
                           language: str = i18n.DEFAULT) -> bool:
    tid = norm_id(task_id)
    task = alm.get(tid)
    if task.state != "open" or labels["review"] not in task.labels:
        return False
    used = sum(bool(find(CI_RETRY, c)) for c in task.comments)
    if used >= max_retries:
        exhausted = i18n.t(language, "comment.ci_retry_exhausted", max=max_retries, url=run_url)
        alm.remove_labels(tid, [labels["review"]])
        alm.add_labels(tid, [labels["blocked"], f"{labels['blocked_prefix']}{Premise.VERIFICATION.value}"])
        alm.comment(tid, f"{exhausted}\n{marker('blocked', category=Premise.VERIFICATION.value)}")
        open_hole(alm, tid, Premise.VERIFICATION.value, exhausted, [], run_url, language)
        return False
    alm.remove_labels(tid, [labels["review"]])
    alm.add_labels(tid, [labels["in_progress"]])
    note = i18n.t(language, "comment.ci_retry", url=run_url, n=used + 1, max=max_retries)
    alm.comment(tid, f"{note}\n{marker('ci-retry', run=ci_run)}")
    alm.trigger_agent(tid, ci_run)
    return True


def accept(alm: ALM, labels: dict, task_id: str, who: str, language: str = i18n.DEFAULT) -> None:
    blocked_categories = [x for x in alm.get(task_id).labels if x.startswith(labels["blocked_prefix"])]
    alm.remove_labels(task_id, [labels["review"], labels["rejected"], labels["hold"], labels["blocked"],
                                *blocked_categories])
    alm.add_labels(task_id, [labels["accepted"]])
    alm.comment(task_id, f"{i18n.t(language, 'comment.accept', who=who)}\n{marker('accept')}")


def rework(alm: ALM, labels: dict, task_id: str, who: str, reason: str, language: str = i18n.DEFAULT) -> None:
    if not reason:
        raise ValueError("rework needs a one-line reason (--reason)")
    alm.remove_labels(task_id, [labels["review"]])
    alm.add_labels(task_id, [labels["rejected"], labels["ready"]])
    alm.comment(task_id, f"{i18n.t(language, 'comment.rework', who=who, reason=reason)}\n{marker('rework')}")


def take_over(alm: ALM, labels: dict, task_id: str, who: str, branch: str, language: str = i18n.DEFAULT) -> None:
    alm.remove_labels(task_id, [labels["in_progress"], labels["blocked"], labels["ready"]])
    alm.add_labels(task_id, [labels["human"]])
    alm.assign(task_id, who)
    alm.comment(task_id, f"{i18n.t(language, 'comment.take_over', who=who, branch=branch)}\n{marker('pull')}")


def hand_back(alm: ALM, labels: dict, task_id: str, handoff: str) -> None:
    alm.comment(task_id, handoff)
    alm.remove_labels(task_id, [labels["human"]])
    alm.add_labels(task_id, [labels["review"]])


def flag_stuck(alm: ALM, task_id: str, hours: int, language: str = i18n.DEFAULT) -> None:
    alm.comment(task_id, f"{i18n.t(language, 'comment.stuck', hours=hours)}\n{marker('stuck')}")


def auto_dispatch(alm: ALM, labels: dict, task_id: str, risk: str, language: str = i18n.DEFAULT) -> None:
    tid = norm_id(task_id)
    alm.add_labels(tid, [labels["in_progress"]])
    alm.comment(tid, f"{i18n.t(language, 'comment.auto_dispatch', risk=risk)}\n{marker('auto-dispatch', risk=risk)}")
    try:
        alm.trigger_agent(tid)
    except Exception:
        alm.remove_labels(tid, [labels["in_progress"]])
        alm.comment(tid, f"{i18n.t(language, 'comment.auto_dispatch_failed')}\n{marker('auto-dispatch-failed')}")
        raise


def post_usage(alm: ALM, task_id: str, usage: dict, language: str = i18n.DEFAULT) -> None:
    attrs = {k: "" if v is None else str(v).replace(" ", "_") for k, v in usage.items()}
    empty = i18n.t(language, "comment.usage.empty")
    shown = {k: empty if v is None else v for k, v in usage.items()}
    alm.comment(task_id, f"{i18n.t(language, 'comment.usage', **shown)}\n{marker('usage', **attrs)}")


def post_opinion(alm: ALM, pr: str, data: dict, head: str, language: str = i18n.DEFAULT) -> None:
    alm.comment(pr, f"{opinion.render(data, language)}\n{marker('opinion', verdict=opinion.verdict(data), head=head)}")
