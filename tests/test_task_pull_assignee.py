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


def _recording_git(monkeypatch, real=task.git):
    calls = []

    def fake(root, *args, check=True):
        calls.append(args)
        return real(root, *args, check=check)

    monkeypatch.setattr(task, "git", fake)
    return calls


def test_pull_fetches_origin_main_and_starts_from_it(cfg, alm, monkeypatch):
    t = alm.create("Fresh start", "")
    calls = _recording_git(monkeypatch)

    task.pull(alm, cfg, t.id, me="jpeng")

    assert ("fetch", "origin", "main") in calls
    assert calls.index(("fetch", "origin", "main")) < next(i for i, c in enumerate(calls) if c[:2] == ("worktree", "add"))


def test_pull_starts_new_branch_from_origin_main_when_available(cfg, alm, monkeypatch):
    t = alm.create("Fresh start", "")
    real = task.git

    def fake(root, *args, check=True):
        if args[:2] == ("rev-parse", "--verify"):
            return "abc123"
        if args[:1] == ("fetch",):
            return ""
        return real(root, *args, check=check)

    calls = []
    monkeypatch.setattr(task, "git", lambda root, *a, check=True: calls.append(a) or (
        "" if a[:2] == ("worktree", "add") else fake(root, *a, check=check)))

    task.pull(alm, cfg, t.id, me="jpeng")

    add = next(c for c in calls if c[:2] == ("worktree", "add"))
    assert add[-1] == "origin/main"


def test_pull_with_existing_branch_does_not_fetch_or_create(cfg, alm, monkeypatch):
    t = alm.create("Existing work", "")
    first = task.pull(alm, cfg, t.id, me="jpeng")
    task.git(cfg.root, "worktree", "remove", str(first.worktree))
    calls = _recording_git(monkeypatch)

    again = task.pull(alm, cfg, t.id, me="jpeng")

    assert again.branch == first.branch
    assert not any(c[0] == "fetch" for c in calls)
    assert not any("-b" in c for c in calls)
    assert again.worktree.exists()


def test_pull_remote_only_branch_fetches_it_before_creating_the_worktree(cfg, alm, monkeypatch):
    t = alm.create("Remote only", "")
    br = task.branch_for(t.id, t.title)
    real = task.git
    calls = []

    def fake(root, *args, check=True):
        calls.append(args)
        if args[:1] == ("branch",) and "--list" in args:
            return ""
        if args[:1] == ("ls-remote",):
            return f"abc\trefs/heads/{br}"
        if args[:1] == ("fetch",) or args[:2] == ("worktree", "add"):
            return ""
        return real(root, *args, check=check)

    monkeypatch.setattr(task, "git", fake)

    task.pull(alm, cfg, t.id, me="jpeng")

    fetch = calls.index(("fetch", "origin", br))
    add = next(i for i, c in enumerate(calls) if c[:2] == ("worktree", "add"))
    assert fetch < add
    assert calls[add][-1] == f"origin/{br}"
