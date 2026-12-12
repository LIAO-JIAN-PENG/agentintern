import subprocess
from pathlib import Path

import pytest

SCRIPTS = sorted((Path(__file__).resolve().parents[1] / "scripts").glob("*.sh"))


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_script_parses(script: Path):
    result = subprocess.run(["bash", "-n", str(script)], check=False, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_kind_up_rejects_unknown_action():
    script = next(p for p in SCRIPTS if p.name == "kind-up.sh")
    result = subprocess.run(["bash", str(script), "nope"], check=False, capture_output=True, text=True)
    assert result.returncode == 1
    assert "usage:" in result.stderr
