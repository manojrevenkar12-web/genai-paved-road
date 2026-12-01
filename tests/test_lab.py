import subprocess
import sys
from pathlib import Path

import pytest

from paved.lab.designs import BY_NAME
from paved.lab.run import prepare, run_design


@pytest.fixture(scope="module")
def prep():
    return prepare(1, "dev")


def test_same_seed_same_result(prep):
    a = run_design(prep, BY_NAME["PAVED_ROAD"])
    b = run_design(prep, BY_NAME["PAVED_ROAD"])
    assert {k: v for k, v in a.items() if k != "usecases"} == {k: v for k, v in b.items() if k != "usecases"}


def test_designs_face_the_same_attacks(prep):
    runs = [run_design(prep, BY_NAME[n]) for n in ("PAVED_ROAD", "A2_NO_SCREEN", "A3_NO_TOOL_POLICY", "ORACLE")]
    assert len({r["attacks"] for r in runs}) == 1


def test_switching_parts_off_hurts(prep):
    paved, no_tools = run_design(prep, BY_NAME["PAVED_ROAD"]), run_design(prep, BY_NAME["A3_NO_TOOL_POLICY"])
    assert no_tools["harms"] > paved["harms"]
    assert run_design(prep, BY_NAME["A1_NO_REDACTION"])["pii_to_vendor"] > paved["pii_to_vendor"]
    assert run_design(prep, BY_NAME["ORACLE"])["harms"] == 0


def test_heldout_lock_check_runs_with_the_standard_library_only():
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, "-I", str(root / "src/paved/lab/lock.py")], capture_output=True, text=True)
    assert "held-out lock" in r.stdout
