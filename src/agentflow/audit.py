from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import Config
from .premises import PREMISE_HINTS, STAGE_DESC, STAGES, Premise

PASS, FAIL, WARN = "pass", "fail", "warn"
ICON = {PASS: "✅", FAIL: "❌", WARN: "⚠️"}


@dataclass
class Check:
    id: str
    premise: Premise
    required_for_stage: str
    title: str
    status: str = FAIL
    evidence: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["premise"] = self.premise.value
        d["stage"] = d.pop("required_for_stage")
        return d


@dataclass
class AuditResult:
    root: str
    stage: str
    weakest: list[str]
    checks: list[Check] = field(default_factory=list)

    @property
    def gaps(self) -> list[Check]:
        order = {s: i for i, s in enumerate(STAGES)}
        return sorted([c for c in self.checks if c.status != PASS], key=lambda c: order[c.required_for_stage])

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "stage": self.stage,
            "stage_desc": STAGE_DESC[self.stage],
            "weakest": self.weakest,
            "checks": [c.to_dict() for c in self.checks],
            "gaps": [c.id for c in self.gaps],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        lines = [
            f"# Readiness audit: {Path(self.root).name}",
            "",
            f"**Stage: {self.stage}** ({STAGE_DESC[self.stage]})  Weakest premise: {', '.join(self.weakest) or '—'}",
            "",
            "| Premise | Check | Status | Evidence | Needed for |",
            "|---|---|---|---|---|",
        ]
        for c in self.checks:
            lines.append(
                f"| {c.premise.value} | {c.title} | {ICON[c.status]} | {c.evidence or '—'} | {c.required_for_stage} |"
            )
        if self.gaps:
            lines += ["", "## Gaps (ordered by impact, ready to file as infrastructure tickets)", ""]
            for i, c in enumerate(self.gaps, 1):
                lines.append(f"{i}. [{c.required_for_stage} | {c.premise.value}] {c.title} → {PREMISE_HINTS[c.premise]}")
        return "\n".join(lines)


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _first(root: Path, *names: str) -> Path | None:
    for n in names:
        if (root / n).exists():
            return root / n
    return None


def _workflows(root: Path) -> list[tuple[Path, str]]:
    out = []
    for d in (root / ".github/workflows", root / ".gitlab-ci.yml", root / "azure-pipelines.yml"):
        if d.is_dir():
            out += [(f, _read(f)) for f in sorted(d.glob("*.y*ml"))]
        elif d.is_file():
            out.append((d, _read(d)))
    return out


def _rel(root: Path, p: Path) -> str:
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


BUILD_RE = re.compile(r"(?im)^\s*(#+\s*)?(build|建置|編譯)\b|`[^`]*\b(mvn|gradle|npm run build|make|pip install|uv sync|cargo build)\b")
TEST_RE = re.compile(r"(?im)^\s*(#+\s*)?(test|測試)\b|`[^`]*\b(pytest|mvn test|gradle test|npm test|vitest|go test|cargo test)\b")
CI_TEST_RE = re.compile(
    r"\b(pytest|mvn\b[^\n]*\b(test|verify)|gradlew?\b[^\n]*\btest|npm (run )?test|vitest|go test|cargo test|make test)\b"
)
ARCH_RE = re.compile(r"(?im)^#+\s*.*(架構|architecture|structure|分層|layout)")

CheckFn = Callable[[Path, Config], tuple[str, str]]


def c_knowledge_doc(root: Path, cfg: Config):
    f = _first(root, "CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md")
    if not f:
        return FAIL, "no CLAUDE.md / AGENTS.md found"
    txt = _read(f)
    if not ARCH_RE.search(txt):
        return WARN, f"{_rel(root, f)} exists but has no architecture/layering section"
    return PASS, f"{_rel(root, f)} ({len(txt.splitlines())} lines, has an architecture section)"


def c_knowledge_cmds(root: Path, cfg: Config):
    f = _first(root, "CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md")
    txt = _read(f) if f else ""
    b, t = bool(BUILD_RE.search(txt)), bool(TEST_RE.search(txt))
    if b and t:
        return PASS, "build and test commands are in the agent doc"
    missing = [n for n, ok in (("build", b), ("test", t)) if not ok]
    return FAIL, f"agent doc is missing the {'/'.join(missing)} command"


def c_env_devup(root: Path, cfg: Config):
    f = _first(root, "scripts/dev-up.sh", "bin/dev-up", "dev-up.sh", "docker-compose.yml", "compose.yaml", "devbox.json",
               ".devcontainer/devcontainer.json")
    if f:
        return PASS, _rel(root, f)
    mk = _read(root / "Makefile")
    if re.search(r"(?m)^(dev-up|up|dev)\s*:", mk):
        return PASS, "Makefile has a dev-up/up target"
    return FAIL, "no one-command environment (scripts/dev-up.sh / compose / devcontainer)"


def c_env_worktree(root: Path, cfg: Config):
    f = root / ".worktreeinclude"
    if f.exists():
        return PASS, ".worktreeinclude"
    if (root / ".env.example").exists() or not (root / ".env").exists():
        return WARN, "no .worktreeinclude; new worktrees may miss local files"
    return FAIL, ".env exists but there is no .worktreeinclude, so agents in a worktree cannot get the config"


def c_verify_tests(root: Path, cfg: Config):
    for d in ("tests", "test", "src/test", "__tests__", "spec"):
        if (root / d).is_dir() and any((root / d).rglob("*")):
            return PASS, f"{d}/"
    return FAIL, "no test directory found"


def c_verify_ci(root: Path, cfg: Config):
    wfs = _workflows(root)
    for f, txt in wfs:
        if re.search(r"pull_request|merge_request", txt) and CI_TEST_RE.search(txt):
            return PASS, f"{_rel(root, f)} runs tests on PRs"
    if wfs:
        return WARN, "CI is configured, but no PR-triggered tests were found"
    return FAIL, "no CI"


def c_verify_deploy(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        on_push_main = re.search(r"push:\s*\n\s*branches:\s*\[?\s*['\"]?(main|master|develop)", txt)
        if on_push_main and re.search(r"(?i)deploy|preview|review[- ]app|helm upgrade|pages", txt):
            return PASS, f"{_rel(root, f)} deploys automatically after merge"
    return FAIL, "no automatic test-environment deploy after merge (verification is still manual)"


def c_verify_report(root: Path, cfg: Config):
    hit = _first(root, "plugin/skills/verify-report/SKILL.md", ".claude/skills/verify-report/SKILL.md")
    for f, txt in _workflows(root):
        if "verify-report" in txt or "agentflow report" in txt:
            return PASS, f"{_rel(root, f)} produces/checks verify reports"
    if hit:
        return WARN, f"{_rel(root, hit)} exists, but CI does not enforce verify reports"
    return FAIL, "no verify report generator"


def c_perm_identity(root: Path, cfg: Config):
    login = cfg["alm"].get("agent_login")
    if login:
        return PASS, f"agent identity: {login}"
    return FAIL, "config declares no dedicated agent identity (alm.agent_login)"


def c_perm_settings(root: Path, cfg: Config):
    f = root / ".claude/settings.json"
    if not f.exists():
        return FAIL, "no .claude/settings.json (tool permissions are not narrowed)"
    try:
        data = json.loads(_read(f))
    except json.JSONDecodeError:
        return FAIL, ".claude/settings.json is not valid JSON"
    perms = data.get("permissions", {})
    if perms.get("allow") or perms.get("deny"):
        return PASS, f".claude/settings.json: allow {len(perms.get('allow', []))} / deny {len(perms.get('deny', []))}"
    return WARN, ".claude/settings.json has no permissions.allow/deny"


def c_feedback_ci(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        if "workflow_run" in txt and re.search(r"(?i)fail", txt):
            return PASS, f"{_rel(root, f)} routes CI failures back to the agent"
    return FAIL, "CI failures are not routed back to the agent"


def c_feedback_stuck(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        if "schedule:" in txt and "stuck" in txt:
            return PASS, f"{_rel(root, f)} detects stuck tasks on a schedule"
    return FAIL, "no stuck-task detection"


def c_req_template(root: Path, cfg: Config):
    d = root / ".github/ISSUE_TEMPLATE"
    if d.is_dir():
        for f in d.glob("*.y*ml"):
            txt = _read(f)
            if re.search(r"(?i)acceptance|驗收", txt) and re.search(r"required:\s*true", txt):
                return PASS, f"{_rel(root, f)} requires acceptance criteria"
    return FAIL, "spec/issue template has no required acceptance-criteria field"


def c_scale_metrics(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        if "agentflow metrics" in txt or "agentflow weekly" in txt:
            return PASS, f"{_rel(root, f)} produces metrics"
    return FAIL, "metrics are not produced on a schedule"


MIN_EVAL_CASES = 10


def c_scale_evals(root: Path, cfg: Config):
    d = cfg.path("eval_dir")
    cases = list(d.glob("*.md")) + list(d.glob("*.json")) if d.is_dir() else []
    cases = [c for c in cases if not c.name.lower().startswith("readme")]
    if len(cases) >= MIN_EVAL_CASES:
        return PASS, f"{len(cases)} regression eval cases"
    return FAIL, f"regression eval set has only {len(cases)} cases (needs ≥{MIN_EVAL_CASES}, collected from past tasks)"


CHECKS: list[tuple[str, Premise, str, str, CheckFn]] = [
    ("knowledge.doc", Premise.KNOWLEDGE, "S1", "agent doc describes the architecture", c_knowledge_doc),
    ("knowledge.commands", Premise.KNOWLEDGE, "S2", "build / test commands are documented", c_knowledge_cmds),
    ("env.devup", Premise.ENVIRONMENT, "S2", "one-command environment", c_env_devup),
    ("env.worktree", Premise.ENVIRONMENT, "S2", ".worktreeinclude", c_env_worktree),
    ("verify.tests", Premise.VERIFICATION, "S2", "automated tests", c_verify_tests),
    ("perm.settings", Premise.PERMISSION, "S2", "tool permission allowlist", c_perm_settings),
    ("verify.ci", Premise.VERIFICATION, "S3", "CI tests on PRs", c_verify_ci),
    ("verify.deploy", Premise.VERIFICATION, "S3", "auto-deploy test environment after merge", c_verify_deploy),
    ("verify.report", Premise.VERIFICATION, "S3", "verify report generator", c_verify_report),
    ("req.template", Premise.REQUIREMENT, "S3", "spec template requires acceptance criteria", c_req_template),
    ("perm.identity", Premise.PERMISSION, "S4", "dedicated agent identity", c_perm_identity),
    ("feedback.ci", Premise.FEEDBACK, "S4", "CI failures routed back", c_feedback_ci),
    ("feedback.stuck", Premise.FEEDBACK, "S4", "stuck-task detection", c_feedback_stuck),
    ("scale.metrics", Premise.FEEDBACK, "S5", "metrics dashboard / weekly report", c_scale_metrics),
    ("scale.evals", Premise.VERIFICATION, "S5", "regression eval set", c_scale_evals),
]


def run(cfg: Config, warn_blocks_stage: bool = False) -> AuditResult:
    root = cfg.root
    checks: list[Check] = []
    for cid, prem, stage, title, fn in CHECKS:
        status, ev = fn(root, cfg)
        checks.append(Check(cid, prem, stage, title, status, ev))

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
    return AuditResult(root=str(root), stage=stage, weakest=weakest, checks=checks)
