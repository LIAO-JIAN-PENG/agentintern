import tomllib
from importlib.metadata import version
from pathlib import Path

import agentintern

PYPROJECT = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))


def test_pyproject_reads_the_version_from_the_package():
    assert "version" not in PYPROJECT["project"]
    assert "version" in PYPROJECT["project"]["dynamic"]
    assert PYPROJECT["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "agentintern.__version__"}


def test_installed_version_matches_the_package_version():
    assert version("agentintern") == agentintern.__version__
