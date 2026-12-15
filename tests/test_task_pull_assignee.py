from agentintern import i18n, task
from agentintern.alm.github import GitHubALM
from agentintern.cli import main
from agentintern.cli.output import me


def test_github_current_user_is_the_logged_in_gh_account():
    calls = []
    alm = GitHubALM("o/r", runner=lambda args, stdin=None: calls.append(args) or "LIAO-JIAN-PENG\n")

    assert alm.current_user() == "LIAO-JIAN-PENG"
    assert calls == [["api", "user", "--jq", ".login"]]


def test_me_defaults_to_the_alm_account(alm, monkeypatch):
    monkeypatch.delenv("AGENTINTERN_ME", raising=False)
    monkeypatch.setenv("USER", "jpeng")

    assert me(alm) == alm.current_user()


def test_me_prefers_the_environment_override(alm, monkeypatch):
    monkeypatch.setenv("AGENTINTERN_ME", "someone")

    assert me(alm) == "someone"


def test_pull_reports_when_the_assignee_did_not_stick(cfg, alm):
    t = alm.create("Pull me", "")
    alm.assign = lambda task_id, login: None

    assert task.pull(alm, cfg, t.id, me="jpeng").assigned is False


def test_pull_cli_warns_but_completes(cfg, alm, monkeypatch, capsys):
    t = alm.create("Pull me", "")
    monkeypatch.setattr(type(alm), "assign", lambda self, task_id, login: None)
    monkeypatch.chdir(cfg.root)
    monkeypatch.setenv("AGENTINTERN_ME", "jpeng")

    assert main(["task", "pull", t.id]) == 0
    captured = capsys.readouterr()
    assert i18n.t("en", "task.pull.not_assigned", task=t.id, who="jpeng") in captured.err
    assert "worktree:" in captured.out
