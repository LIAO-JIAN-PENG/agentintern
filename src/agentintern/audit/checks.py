from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from .. import i18n
from ..config import Config
from ..premises import Premise
from .model import FAIL, PASS, WARN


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


def _without_comments(text: str) -> str:
    return COMMENT_RE.sub(lambda m: m.group(1) or "", text)


def _workflows(root: Path) -> list[tuple[Path, str]]:
    out = []
    for d in (root / ".github/workflows", root / ".gitlab-ci.yml", root / "azure-pipelines.yml"):
        if d.is_dir():
            out += [(f, _without_comments(_read(f))) for f in sorted(d.glob("*.y*ml"))]
        elif d.is_file():
            out.append((d, _without_comments(_read(d))))
    return out


def _rel(root: Path, p: Path) -> str:
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


BUILD_RE = re.compile(r"(?im)^\s*(#+\s*)?(build|建置|編譯)\b|`[^`]*\b(mvn|gradle|npm run build|make|pip install|uv sync|cargo build)\b")
MORE_TEST_COMMANDS = "|".join([
    r"pnpm (?:(?:-r|--recursive|--if-present|(?:--filter|-F)[= ]\S+) )*(?:run )?test",
    r"(?:yarn|bun) (?:run )?test",
    r"(?:deno|dotnet|mvnw|gradlew) test",
    r"node (?:(?:(?:--import|--require|--loader|-r) [^-\s]\S*|-[\w-]+(?:=\S+)?) )*--test(?![\w-])",
    r"python[\d.]* -m unittest",
])
TEST_RE = re.compile(
    r"(?im)^\s*(#+\s*)?(test|測試)\b|`[^`]*\b(pytest|mvn test|gradle test|npm test|vitest|go test|cargo test|"
    + MORE_TEST_COMMANDS + r")\b"
)
CI_TEST_RE = re.compile(
    r"\b(pytest|mvnw?\b[^\n]*\b(test|verify)|gradlew?\b[^\n]*\btest|npm (run )?test|vitest|go test|cargo test|make test|"
    + MORE_TEST_COMMANDS + r")\b"
)
ARCH_RE = re.compile(r"(?im)^#+\s*.*(架構|architecture|structure|分層|layout)")
TEST_FILE_RE = re.compile(
    r"(^|/)(__tests__/.+|test_[^/]*\.py|[^/]*_test\.(py|go)|[^/]*\.(test|spec)\.([cm]?[jt]sx?|vue|svelte|coffee))$"
)
COMMENT_RE = re.compile(r"""(?m)((?<!\w)(?:"(?:\\.|[^"\\\n])*"|'[^'\n]*'))|(?<!\S)#.*$""")
SAME_CONDITION = r"(?:(?!&&|\|\|)[^\n])*?"
FAILED_RUN_RE = re.compile(
    rf"""(?i)conclusion{SAME_CONDITION}['"]failure['"]|['"]failure['"]{SAME_CONDITION}conclusion|"""
    r"""conclusion[\s}"']*!=\s*['"]success['"]"""
)
THIRD_PARTY_DIRS = {"node_modules", "vendor", "dist", "build", ".venv", "venv"}

CheckFn = Callable[[Path, Config], tuple[str, str]]


def say(cfg: Config, key: str, **params: object) -> str:
    return i18n.t(cfg.language, f"check.{key}", **params)


def c_knowledge_doc(root: Path, cfg: Config):
    f = _first(root, "CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md")
    if not f:
        return FAIL, say(cfg, "knowledge.doc.missing")
    txt = _read(f)
    if not ARCH_RE.search(txt):
        return WARN, say(cfg, "knowledge.doc.no_architecture", file=_rel(root, f))
    return PASS, say(cfg, "knowledge.doc.ok", file=_rel(root, f), lines=len(txt.splitlines()))


def c_knowledge_cmds(root: Path, cfg: Config):
    f = _first(root, "CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md")
    txt = _read(f) if f else ""
    b, t = bool(BUILD_RE.search(txt)), bool(TEST_RE.search(txt))
    if b and t:
        return PASS, say(cfg, "knowledge.commands.ok")
    missing = [n for n, ok in (("build", b), ("test", t)) if not ok]
    return FAIL, say(cfg, "knowledge.commands.missing", missing="/".join(missing))


def c_env_devup(root: Path, cfg: Config):
    f = _first(root, "scripts/dev-up.sh", "bin/dev-up", "dev-up.sh", "docker-compose.yml", "compose.yaml", "devbox.json",
               ".devcontainer/devcontainer.json")
    if f:
        return PASS, _rel(root, f)
    mk = _read(root / "Makefile")
    if re.search(r"(?m)^(dev-up|up|dev)\s*:", mk):
        return PASS, say(cfg, "env.devup.makefile")
    return FAIL, say(cfg, "env.devup.missing")


def c_env_worktree(root: Path, cfg: Config):
    f = root / ".worktreeinclude"
    if f.exists():
        return PASS, ".worktreeinclude"
    if (root / ".env.example").exists() or not (root / ".env").exists():
        return WARN, say(cfg, "env.worktree.warn")
    return FAIL, say(cfg, "env.worktree.missing")


def _is_third_party(root: Path, rel: Path) -> bool:
    return any(d.name in THIRD_PARTY_DIRS or (root / d / "pyvenv.cfg").exists() for d in rel.parents[:-1])


def _colocated_test(root: Path) -> str | None:
    listing = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        check=False,
    )
    for name in map(os.fsdecode, listing.stdout.split(b"\0")):
        if TEST_FILE_RE.search(name) and (root / name).is_file() and not _is_third_party(root, Path(name)):
            return name
    return None


def c_verify_tests(root: Path, cfg: Config):
    for d in ("tests", "test", "src/test", "__tests__", "spec"):
        if (root / d).is_dir() and any((root / d).rglob("*")):
            return PASS, f"{d}/"
    if found := _colocated_test(root):
        return PASS, found
    return FAIL, say(cfg, "verify.tests.missing")


def c_verify_ci(root: Path, cfg: Config):
    wfs = _workflows(root)
    for f, txt in wfs:
        if re.search(r"pull_request|merge_request", txt) and CI_TEST_RE.search(txt):
            return PASS, say(cfg, "verify.ci.ok", file=_rel(root, f))
    if wfs:
        return WARN, say(cfg, "verify.ci.warn")
    return FAIL, say(cfg, "verify.ci.missing")


def c_verify_deploy(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        on_push_main = re.search(r"push:\s*\n\s*branches:\s*\[?\s*['\"]?(main|master|develop)", txt)
        if on_push_main and re.search(r"(?i)deploy|preview|review[- ]app|helm upgrade|pages", txt):
            return PASS, say(cfg, "verify.deploy.ok", file=_rel(root, f))
    return FAIL, say(cfg, "verify.deploy.missing")


def c_verify_report(root: Path, cfg: Config):
    hit = _first(root, "plugin/skills/verify-report/SKILL.md", ".claude/skills/verify-report/SKILL.md")
    for f, txt in _workflows(root):
        if "verify-report" in txt or "agentintern report" in txt:
            return PASS, say(cfg, "verify.report.ok", file=_rel(root, f))
    if hit:
        return WARN, say(cfg, "verify.report.warn", file=_rel(root, hit))
    return FAIL, say(cfg, "verify.report.missing")


def c_perm_identity(root: Path, cfg: Config):
    login = cfg["alm"].get("agent_login")
    if login:
        return PASS, say(cfg, "perm.identity.ok", login=login)
    return FAIL, say(cfg, "perm.identity.missing")


def c_perm_settings(root: Path, cfg: Config):
    f = root / ".claude/settings.json"
    if not f.exists():
        return FAIL, say(cfg, "perm.settings.missing")
    try:
        data = json.loads(_read(f))
    except json.JSONDecodeError:
        return FAIL, say(cfg, "perm.settings.invalid")
    perms = data.get("permissions", {})
    if perms.get("allow") or perms.get("deny"):
        return PASS, say(cfg, "perm.settings.ok", allow=len(perms.get("allow", [])), deny=len(perms.get("deny", [])))
    return WARN, say(cfg, "perm.settings.empty")


def c_feedback_ci(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        if "workflow_run" in txt and FAILED_RUN_RE.search(txt):
            return PASS, say(cfg, "feedback.ci.ok", file=_rel(root, f))
    return FAIL, say(cfg, "feedback.ci.missing")


def c_feedback_stuck(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        if "schedule:" in txt and "stuck" in txt:
            return PASS, say(cfg, "feedback.stuck.ok", file=_rel(root, f))
    return FAIL, say(cfg, "feedback.stuck.missing")


def c_req_template(root: Path, cfg: Config):
    d = root / ".github/ISSUE_TEMPLATE"
    if d.is_dir():
        for f in d.glob("*.y*ml"):
            txt = _read(f)
            if re.search(r"(?i)acceptance|驗收", txt) and re.search(r"required:\s*true", txt):
                return PASS, say(cfg, "req.template.ok", file=_rel(root, f))
    return FAIL, say(cfg, "req.template.missing")


def c_scale_metrics(root: Path, cfg: Config):
    for f, txt in _workflows(root):
        if "agentintern metrics" in txt or "agentintern weekly" in txt:
            return PASS, say(cfg, "scale.metrics.ok", file=_rel(root, f))
    return FAIL, say(cfg, "scale.metrics.missing")


MIN_EVAL_CASES = 10


def c_scale_evals(root: Path, cfg: Config):
    d = cfg.path("eval_dir")
    cases = list(d.glob("*.md")) + list(d.glob("*.json")) if d.is_dir() else []
    cases = [c for c in cases if not c.name.lower().startswith("readme")]
    if len(cases) >= MIN_EVAL_CASES:
        return PASS, say(cfg, "scale.evals.ok", count=len(cases))
    return FAIL, say(cfg, "scale.evals.missing", count=len(cases), minimum=MIN_EVAL_CASES)


CHECKS: list[tuple[str, Premise, str, CheckFn]] = [
    ("knowledge.doc", Premise.KNOWLEDGE, "S1", c_knowledge_doc),
    ("knowledge.commands", Premise.KNOWLEDGE, "S2", c_knowledge_cmds),
    ("env.devup", Premise.ENVIRONMENT, "S2", c_env_devup),
    ("env.worktree", Premise.ENVIRONMENT, "S2", c_env_worktree),
    ("verify.tests", Premise.VERIFICATION, "S2", c_verify_tests),
    ("perm.settings", Premise.PERMISSION, "S2", c_perm_settings),
    ("verify.ci", Premise.VERIFICATION, "S3", c_verify_ci),
    ("verify.deploy", Premise.VERIFICATION, "S3", c_verify_deploy),
    ("verify.report", Premise.VERIFICATION, "S3", c_verify_report),
    ("req.template", Premise.REQUIREMENT, "S3", c_req_template),
    ("perm.identity", Premise.PERMISSION, "S4", c_perm_identity),
    ("feedback.ci", Premise.FEEDBACK, "S4", c_feedback_ci),
    ("feedback.stuck", Premise.FEEDBACK, "S4", c_feedback_stuck),
    ("scale.metrics", Premise.FEEDBACK, "S5", c_scale_metrics),
    ("scale.evals", Premise.VERIFICATION, "S5", c_scale_evals),
]
