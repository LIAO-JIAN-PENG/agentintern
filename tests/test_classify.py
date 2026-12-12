from agentintern.classify import NO_CRITERIA, classify

HIGH = ["**/auth/**", "**/migration*/**", ".github/workflows/**"]

GOOD = """\
### Goal
Add `--json` output

### Acceptance criteria
- `agentintern audit --json` output contains a `stage` field
- returns stage = S0 when CLAUDE.md is missing

### Scope
- src/agentintern/audit.py
"""


def test_routine_when_criteria_observable():
    r = classify(GOOD, "S2", HIGH)
    assert r.verdict == "routine", r.reasons
    assert r.risk == "low"


def test_no_criteria_is_complex():
    r = classify("### Goal\nmake it better\n", "S4", HIGH)
    assert r.verdict == "complex"
    assert NO_CRITERIA in r.reasons


def test_vague_criterion_gets_rewrite_suggestion():
    r = classify("## Acceptance criteria\n- the UI is more user friendly\n", "S4", HIGH)
    assert r.verdict == "complex"
    assert r.criteria[0].automatable == "no"
    assert r.suggestions


def test_high_risk_path_needs_s3_and_human_review():
    body = GOOD.replace("src/agentintern/audit.py", "src/auth/login.py")
    r = classify(body, "S2", HIGH)
    assert r.risk == "high" and r.human_code_review
    assert r.required_stage == "S3" and r.verdict == "complex"
    assert classify(body, "S3", HIGH).verdict == "routine"


def test_ui_criteria_need_s3():
    body = "## Acceptance criteria\n- the list page shows 10 rows in the browser\n"
    assert classify(body, "S2", HIGH).required_stage == "S3"


def test_issue_form_plain_text_block():
    body = "### Acceptance criteria\n\noutput contains a stage field\n\n### Scope\n\n_No response_\n"
    r = classify(body, "S2", HIGH)
    assert len(r.criteria) == 1 and r.verdict == "routine"
