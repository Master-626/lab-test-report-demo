import subprocess
import sys
from pathlib import Path

import pytest

from testreport.analysis import analyze

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "sample_inputs"
SPEC = ROOT / "specs" / "spec_limits.yaml"


@pytest.fixture(scope="session")
def result():
    return analyze(INPUT, SPEC)


@pytest.fixture(scope="session")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "testreport",
            "run",
            "--input",
            str(INPUT),
            "--spec",
            str(SPEC),
            "--out",
            str(out),
            "--lang",
            "zh,en",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stderr
    assert "FAIL" in completed.stdout and "98.77%" in completed.stdout
    return out
