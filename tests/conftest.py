import subprocess
from pathlib import Path

import pytest

from agentintern import config
from agentintern.alm import LocalALM


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    return tmp_path


@pytest.fixture
def cfg(repo: Path):
    (repo / ".agentintern").mkdir()
    (repo / ".agentintern/config.toml").write_text('[alm]\nprovider = "local"\nagent_login = "bot"\n')
    return config.load(repo)


@pytest.fixture
def alm(cfg):
    return LocalALM(cfg.root / ".agentintern/local-alm.json", me="tester")
