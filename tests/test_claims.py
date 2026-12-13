import subprocess
from datetime import UTC, datetime, timedelta

import pytest

from agentintern import claims
from agentintern.cli import main

T0 = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def test_second_session_cannot_claim_a_held_item(repo):
    claims.claim(repo, "pr", "104", "session-a", "review", now=T0)
    with pytest.raises(claims.ClaimHeld) as e:
        claims.claim(repo, "pr", "#104", "session-b", now=T0 + timedelta(minutes=5))
    assert e.value.claim.session == "session-a"
    assert "session-a" in str(e.value) and "review" in str(e.value)
    assert T0.astimezone().strftime("%Y-%m-%d %H:%M") in str(e.value)


def test_same_session_renews_without_losing_acquired_time(repo):
    first = claims.claim(repo, "issue", "95", "session-a", "dispatch", now=T0)
    renewed = claims.claim(repo, "issue", "95", "session-a", now=T0 + timedelta(minutes=20))
    assert renewed.acquired_at == first.acquired_at
    assert renewed.purpose == "dispatch"
    assert renewed.expires_at > first.expires_at
    with pytest.raises(claims.ClaimHeld):
        claims.claim(repo, "issue", "95", "session-b", now=T0 + timedelta(minutes=45))


def test_expired_claim_can_be_taken_over(repo):
    claims.claim(repo, "pr", "104", "session-a", now=T0, ttl=timedelta(minutes=30))
    c = claims.claim(repo, "pr", "104", "session-b", "merge", now=T0 + timedelta(minutes=31))
    assert c.session == "session-b"
    assert c.acquired_at == (T0 + timedelta(minutes=31)).isoformat()


def test_release_only_drops_own_claims(repo):
    claims.claim(repo, "pr", "1", "session-a", now=T0)
    claims.claim(repo, "issue", "2", "session-a", now=T0)
    claims.claim(repo, "pr", "3", "session-b", now=T0)
    with pytest.raises(claims.ClaimHeld):
        claims.release(repo, "session-a", "pr", "3", now=T0)
    released = claims.release(repo, "session-a", now=T0)
    assert {c.key for c in released} == {"pr-1", "issue-2"}
    assert [c.key for c in claims.active(repo, now=T0)] == ["pr-3"]


def test_active_skips_expired_claims(repo):
    claims.claim(repo, "pr", "1", "session-a", now=T0, ttl=timedelta(minutes=5))
    claims.claim(repo, "pr", "2", "session-a", now=T0, ttl=timedelta(minutes=60))
    assert [c.key for c in claims.active(repo, now=T0 + timedelta(minutes=10))] == ["pr-2"]


def test_claims_are_shared_across_worktrees(repo, tmp_path_factory):
    wt = tmp_path_factory.mktemp("wt") / "other"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "other", str(wt)], check=True)
    claims.claim(repo, "pr", "7", "session-a", now=T0)
    assert claims.claims_dir(wt) == claims.claims_dir(repo)
    with pytest.raises(claims.ClaimHeld):
        claims.claim(wt, "pr", "7", "session-b", now=T0)


def test_rejects_unknown_kind_and_unsafe_number(repo):
    with pytest.raises(ValueError):
        claims.claim(repo, "branch", "7", "s")
    with pytest.raises(ValueError):
        claims.claim(repo, "pr", "../7", "s")


def test_cli_reports_holder_and_fails_for_other_session(cfg, capsys):
    root = str(cfg.root)
    assert main(["-C", root, "claim", "pr", "104", "--session", "a", "--purpose", "review"]) == 0
    assert main(["-C", root, "claim", "pr", "104", "--session", "b"]) == 1
    assert "held by session a (review)" in capsys.readouterr().err
    assert main(["-C", root, "claims"]) == 0
    assert "pr #104 held by session a" in capsys.readouterr().out
    assert main(["-C", root, "release", "--session", "a"]) == 0
    assert "released pr #104" in capsys.readouterr().out
    assert main(["-C", root, "claim", "pr", "104", "--session", "b"]) == 0


def test_cli_takes_session_from_environment(cfg, monkeypatch, capsys):
    monkeypatch.setenv("AGENTINTERN_SESSION", "env-session")
    assert main(["-C", str(cfg.root), "claim", "issue", "9"]) == 0
    assert main(["-C", str(cfg.root), "claims"]) == 0
    assert "env-session" in capsys.readouterr().out
    monkeypatch.delenv("AGENTINTERN_SESSION")
    assert main(["-C", str(cfg.root), "claim", "issue", "10"]) == 1
