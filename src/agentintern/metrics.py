from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial

from . import i18n
from .alm import Comment, Source, Task
from .classify import CAUSED_BY_RE, TASK_TYPES, UNKNOWN_TYPE
from .config import Config
from .markers import (
    ACCEPT,
    BLOCKED,
    CLASSIFY_TYPE,
    HANDOFF,
    PULL,
    REWORK,
    VERIFY,
    find,
    has_dispatch_signal,
    parse_usage,
    trusted,
    untrusted_markers,
)
from .premises import Premise

INTERVENE_RE = re.compile(r"(?im)^/(?:intervention|介入)\s+(\d+)\s*(m|min|分|分鐘|h|hr|小時)?")
HOUR_UNITS = ("h", "hr", "小時")
OBSERVATION = timedelta(days=14)


def _category(raw: str) -> str:
    try:
        return Premise.parse(raw).value
    except ValueError:
        return raw


def _dt(s: str) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s)


@dataclass
class TaskUsage:
    id: str
    model: str | None = None
    tokens: int | None = None
    cost_usd: float | None = None
    duration_s: float | None = None


@dataclass
class Metrics:
    window_days: int
    dispatched: int = 0
    accepted: int = 0
    rework: int = 0
    blocked: int = 0
    in_progress: int = 0
    stuck: list[str] = field(default_factory=list)
    first_pass_rate: float | None = None
    blocked_rate: float | None = None
    lead_time_h_median: float | None = None
    intervention_min_avg: float | None = None
    touches_avg: float | None = None
    review_wait_h_median: float | None = None
    blocked_by_category: dict[str, int] = field(default_factory=dict)
    cost_per_accepted_usd: float | None = None
    task_usage: list[TaskUsage] = field(default_factory=list)
    first_pass_rate_by_model: dict[str, float] = field(default_factory=dict)
    first_pass: int = 0
    accepted_with_cost: int = 0
    first_pass_by_model: dict[str, int] = field(default_factory=dict)
    accepted_by_model: dict[str, int] = field(default_factory=dict)
    defective: int = 0
    observed: int = 0
    issues_read: int = 0
    untrusted_ignored: int = 0
    first_pass_by_type: dict[str, int] = field(default_factory=dict)
    accepted_by_type: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _is_agent_task(t: Task, L: dict) -> bool:
    agent_labels = {L["ready"], L["in_progress"], L["review"], L["blocked"], L["accepted"], L["rejected"], L["human"]}
    return bool(agent_labels & set(t.labels)) or any(has_dispatch_signal(c) for c in t.comments)


def task_type(t: Task) -> str:
    recorded = next((found[1] for c in reversed(t.comments) if (found := find(CLASSIFY_TYPE, c))), UNKNOWN_TYPE)
    return recorded if recorded in TASK_TYPES else UNKNOWN_TYPE


def _handoff_minutes(t: Task) -> int:
    total = 0.0
    pulled: datetime | None = None
    for c in t.comments:
        at = _dt(c.created_at)
        if find(PULL, c):
            pulled = at
        elif find(HANDOFF, c) and pulled and at:
            total += max((at - pulled).total_seconds(), 0) / 60
            pulled = None
    return round(total)


def touch_count(t: Task) -> int:
    return sum(bool(find(ACCEPT, c) or find(REWORK, c) or find(PULL, c)) for c in t.comments)


def review_wait_hours(t: Task) -> float:
    total = 0.0
    reported: datetime | None = None
    for c in t.comments:
        at = _dt(c.created_at)
        if find(VERIFY, c):
            reported = at
        elif (find(ACCEPT, c) or find(REWORK, c)) and reported and at:
            total += max((at - reported).total_seconds(), 0) / 3600
            reported = None
    return total


def intervention_minutes(t: Task) -> int:
    total = _handoff_minutes(t)
    for c in (c for c in t.comments if trusted("intervention", c)):
        for m in INTERVENE_RE.finditer(c.body):
            n = int(m.group(1))
            total += n * 60 if (m.group(2) or "m").lower() in HOUR_UNITS else n
    return total


def untrusted_records(c: Comment) -> int:
    interventions = 0 if trusted("intervention", c) else len(INTERVENE_RE.findall(c.body))
    return untrusted_markers(c) + interventions


def _number(raw: str | None, kind: type) -> float | int | None:
    try:
        return kind(raw) if raw else None
    except ValueError:
        return None


def _sum(values: list) -> float | int | None:
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def task_usage(t: Task) -> TaskUsage | None:
    records = [(_dt(c.created_at) or datetime.min.replace(tzinfo=UTC), i, u)
               for i, c in enumerate(t.comments) if trusted("usage", c) and (u := parse_usage(c.body)) is not None]
    if not records:
        return None
    records.sort(key=lambda r: r[:2])
    usages = [r[2] for r in records]
    tokens = [_sum([_number(u.get("input_tokens"), int), _number(u.get("output_tokens"), int)]) for u in usages]
    cost = _sum([_number(u.get("cost_usd"), float) for u in usages])
    duration = _sum([_number(u.get("duration_s"), float) for u in usages])
    return TaskUsage(
        id=t.id,
        model=usages[-1].get("model") or None,
        tokens=_sum(tokens),
        cost_usd=None if cost is None else round(cost, 6),
        duration_s=None if duration is None else round(duration, 3),
    )


def _accepted_at(t: Task) -> datetime | None:
    marked = [c.created_at for c in t.comments if find(ACCEPT, c)]
    return _dt(marked[0] if marked else t.closed_at)


def _unknown_author(task_id: str) -> Source:
    return "outsider"


def _bugs_by_cause(tasks: list[Task], observed: set[str],
                   author_source: Callable[[str], Source]) -> tuple[defaultdict[str, list[datetime]], int]:
    opened: defaultdict[str, list[datetime]] = defaultdict(list)
    ignored = 0
    for t in tasks:
        causes = {cause for named in CAUSED_BY_RE.finditer(t.body) for cause in re.findall(r"\d+", named.group(1))}
        if not causes & observed:
            continue
        if author_source(t.id) == "outsider":
            ignored += 1
            continue
        for cause in causes:
            opened[cause].append(_dt(t.created_at))
    return opened, ignored


def _post_accept(tasks: list[Task], cfg: Config, now: datetime,
                 reverts: Callable[[str], dict[str, list[str]]] | None,
                 author_source: Callable[[str], Source]) -> tuple[int, int, int]:
    accepted = {t.id: at for t in tasks if cfg.labels["accepted"] in t.labels and (at := _accepted_at(t))}
    observed = {tid: at for tid, at in accepted.items() if now - at >= OBSERVATION}
    if not observed:
        return 0, 0, 0
    defects, ignored = _bugs_by_cause(tasks, set(observed), author_source)
    if reverts:
        since = min(observed.values()).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        for tid, times in reverts(since).items():
            defects[tid] += [_dt(x) for x in times]
    defective = sum(any(at <= x <= at + OBSERVATION for x in defects[tid]) for tid, at in observed.items())
    return defective, len(observed), ignored


def compute(tasks: list[Task], cfg: Config, days: int = 7, now: datetime | None = None,
            reverts: Callable[[str], dict[str, list[str]]] | None = None,
            author_source: Callable[[str], Source] = _unknown_author) -> Metrics:
    now = now or datetime.now(UTC)
    since = now - timedelta(days=days)
    L = cfg.labels
    m = Metrics(window_days=days)
    cats: Counter = Counter()
    first_pass = 0
    accepted_by_model: Counter = Counter()
    first_pass_by_model: Counter = Counter()
    accepted_by_type: Counter = Counter()
    first_pass_by_type: Counter = Counter()
    leads: list[float] = []
    interventions: list[int] = []
    touches: list[int] = []
    waits: list[float] = []
    accepted_costs: list[float] = []

    for t in tasks:
        upd = _dt(t.updated_at) or _dt(t.created_at)
        if upd and upd < since:
            continue
        m.untrusted_ignored += sum(untrusted_records(c) for c in t.comments)
        if not _is_agent_task(t, L):
            continue
        m.dispatched += 1
        reworks = sum(bool(find(REWORK, c)) for c in t.comments)
        m.rework += reworks
        blocks = [find(BLOCKED, c) for c in t.comments]
        blocks = [_category(b.group(1)) for b in blocks if b]
        if blocks:
            m.blocked += 1
            cats.update(set(blocks))
        usage = task_usage(t)
        if usage:
            m.task_usage.append(usage)
        if L["accepted"] in t.labels:
            m.accepted += 1
            if usage and usage.cost_usd is not None:
                accepted_costs.append(usage.cost_usd)
            model = usage.model if usage else None
            passed = reworks == 0 and not blocks
            if passed:
                first_pass += 1
            kind = task_type(t)
            accepted_by_type[kind] += 1
            first_pass_by_type[kind] += passed
            if model:
                accepted_by_model[model] += 1
                first_pass_by_model[model] += passed
            c0, c1 = _dt(t.created_at), _dt(t.closed_at)
            if c0 and c1:
                leads.append((c1 - c0).total_seconds() / 3600)
        if L["in_progress"] in t.labels:
            m.in_progress += 1
            if upd and now - upd > timedelta(hours=cfg["stuck"]["hours"]):
                m.stuck.append(t.id)
        iv = intervention_minutes(t)
        if iv:
            interventions.append(iv)
        touches.append(touch_count(t))
        wait = review_wait_hours(t)
        if wait:
            waits.append(wait)

    m.defective, m.observed, ignored_bugs = _post_accept(tasks, cfg, now, reverts, author_source)
    m.untrusted_ignored += ignored_bugs
    m.issues_read = len(tasks)
    m.blocked_by_category = {p.value: cats.get(p.value, 0) for p in Premise if cats.get(p.value)}
    if m.accepted:
        m.first_pass_rate = round(first_pass / m.accepted, 3)
    m.first_pass = first_pass
    m.accepted_with_cost = len(accepted_costs)
    m.first_pass_by_model = {k: first_pass_by_model[k] for k in sorted(accepted_by_model)}
    m.accepted_by_model = dict(sorted(accepted_by_model.items()))
    m.first_pass_rate_by_model = {
        k: round(first_pass_by_model[k] / n, 3) for k, n in sorted(accepted_by_model.items())
    }
    kinds = [k for k in (*TASK_TYPES, UNKNOWN_TYPE) if k in accepted_by_type]
    m.accepted_by_type = {k: accepted_by_type[k] for k in kinds}
    m.first_pass_by_type = {k: first_pass_by_type[k] for k in kinds}
    if m.dispatched:
        m.blocked_rate = round(m.blocked / m.dispatched, 3)
    if leads:
        m.lead_time_h_median = round(statistics.median(leads), 1)
    if interventions:
        m.intervention_min_avg = round(sum(interventions) / len(interventions), 1)
    if touches:
        m.touches_avg = round(sum(touches) / len(touches), 1)
    if waits:
        m.review_wait_h_median = round(statistics.median(waits), 1)
    if accepted_costs:
        m.cost_per_accepted_usd = round(sum(accepted_costs) / len(accepted_costs), 4)
    return m


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.0f}%"


def weekly(m: Metrics, stage: str, target: str, weakest: list[str], project: str, week: str = "",
           language: str = i18n.DEFAULT) -> str:
    say = partial(i18n.t, language)
    week = week or datetime.now(UTC).strftime("%G-W%V")
    cats = " | ".join(f"{k} {v}" for k, v in m.blocked_by_category.items()) or "—"
    lead = m.lead_time_h_median if m.lead_time_h_median is not None else "—"
    intervention = m.intervention_min_avg if m.intervention_min_avg is not None else "—"
    touches = m.touches_avg if m.touches_avg is not None else "—"
    review_wait = m.review_wait_h_median if m.review_wait_h_median is not None else "—"
    by_model = " | ".join(
        say("weekly.rate_of", rate=_pct(v), name=k, passed=m.first_pass_by_model[k], total=m.accepted_by_model[k])
        for k, v in m.first_pass_rate_by_model.items()) or "—"
    by_type = " | ".join(
        say("weekly.rate_of", rate=_pct(m.first_pass_by_type[k] / n), name=say(f"task_type.{k}"),
            passed=m.first_pass_by_type[k], total=n)
        for k, n in m.accepted_by_type.items()) or "—"
    first_pass = "—" if m.first_pass_rate is None else say(
        "weekly.rate_counts", rate=_pct(m.first_pass_rate), passed=m.first_pass, total=m.accepted)
    cost = "—" if m.cost_per_accepted_usd is None else say(
        "weekly.cost_coverage", cost=m.cost_per_accepted_usd, covered=m.accepted_with_cost, total=m.accepted)
    after_accept = "—" if not m.observed else say(
        "weekly.defect_counts", defective=m.defective, observed=m.observed, days=OBSERVATION.days,
        read=m.issues_read)
    body = [
        say("weekly.stage", stage=stage, target=target, missing=", ".join(weakest) or "—"),
        "",
        say("weekly.period", dispatched=m.dispatched, accepted=m.accepted, rework=m.rework, blocked=m.blocked,
            in_progress=m.in_progress),
        say("weekly.first_pass", value=first_pass),
        say("weekly.first_pass_by_model", value=by_model),
        say("weekly.first_pass_by_type", value=by_type),
        say("weekly.post_accept", value=after_accept),
        say("weekly.blocked_rate", value=_pct(m.blocked_rate)),
        say("weekly.lead_time", value=lead),
        say("weekly.touches", value=touches),
        say("weekly.review_wait", value=review_wait),
        say("weekly.intervention", value=intervention),
        say("weekly.cost_per_accepted", value=cost),
        say("weekly.blocked_by", value=cats),
        say("weekly.stuck", value=", ".join("#" + s for s in m.stuck) or "—"),
        say("weekly.untrusted", value=m.untrusted_ignored),
    ]
    return (
        f"{say('weekly.title', week=week, project=project)}\n\n```\n" + "\n".join(body) + "\n```\n\n"
        f"{say('weekly.footer')}\n"
    )
