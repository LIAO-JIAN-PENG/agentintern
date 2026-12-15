from agentintern import reports, workflow


def _blocked(task: str, category: str) -> dict:
    data = dict(reports.BLOCKED_EXAMPLE)
    data.update(task=task, category=category)
    return data


def _setup(cfg, alm):
    source = alm.create("source", "", milestone="v1")
    return alm, source.id, cfg.labels


def _holes(alm, source):
    return [t for t in alm.list() if t.id != source]


def test_first_blocked_report_opens_hole(cfg, alm):
    alm, src, labels = _setup(cfg, alm)
    workflow.post_report(alm, labels, src, _blocked(src, "verification"), "zh-TW", "https://ci/run/1")
    [hole] = _holes(alm, src)
    assert "blocked:verification" in hole.title and src in hole.title
    assert hole.milestone == "v1"
    assert "https://ci/run/1" in hole.body and "已嘗試" in hole.body
    assert f"<!-- agentintern:hole source={src} category=verification -->" in hole.body


def test_same_source_and_category_comments_instead(cfg, alm):
    alm, src, labels = _setup(cfg, alm)
    for _ in range(2):
        workflow.post_report(alm, labels, src, _blocked(src, "verification"))
    [hole] = _holes(alm, src)
    assert len(alm.get(hole.id).comments) == 1


def test_different_category_opens_another(cfg, alm):
    alm, src, labels = _setup(cfg, alm)
    workflow.post_report(alm, labels, src, _blocked(src, "verification"))
    workflow.post_report(alm, labels, src, _blocked(src, "environment"))
    assert len(_holes(alm, src)) == 2


def test_run_failed_opens_environment_hole(cfg, alm):
    alm, src, labels = _setup(cfg, alm)
    alm.add_labels(src, [labels["in_progress"]])
    workflow.fail_environment(alm, labels, src, "https://ci/run/2")
    [hole] = _holes(alm, src)
    assert "blocked:environment" in hole.title and "https://ci/run/2" in hole.body
