"""The measure of a cell added and a cell told to leave is held to what was written for it.

`scripts/measure-join-leave.py` judges a run of the tissue against points written before it
(report, 23.83, 23.86 and 23.104). Its self-test takes the counting and each point on rows
written by hand; here it is run with the rest of the tests, and the point about pictures is
broken in the source to see that the self-test notices.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
SCRIPT = SCRIPTS / "measure-join-leave.py"

#: A rule as it is written in the script, and the same rule weakened or turned round.
BROKEN = [
    ("if first(row) not in before", "if False"),
    ('"holds": bool(before) and after > 0 and not lost,', '"holds": not lost,'),
    ('"holds": bool(before) and after > 0 and not lost,', '"holds": bool(before) and not lost,'),
    ('AFTER_THE_ADDITION = ("while_joining", "added",', 'AFTER_THE_ADDITION = ("added",'),
    ('bool(found["pictures"]["holds"])', "True"),
    ('<= CRITERION["tasks_under_after_the_removal"],', "<= 99,"),
    ('"no_request_failed": failed == CRITERION["requests_failed"],', '"no_request_failed": True,'),
]


def _run(script: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(script), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_points_hold_on_rows_written_by_hand() -> None:
    ran = _run(SCRIPT)
    assert ran.returncode == 0, ran.stderr
    assert "self-test: ok" in ran.stdout


@pytest.mark.parametrize(("written", "broken"), BROKEN)
def test_a_point_broken_is_noticed(written: str, broken: str, tmp_path: Path) -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(written) == 1, written
    # The measure finds the harness two folders up from itself: it is given that shape.
    (tmp_path / "scripts").mkdir()
    mutant = tmp_path / "scripts" / "measure-join-leave.py"
    mutant.write_text(source.replace(written, broken), encoding="utf-8")
    ran = _run(mutant)
    assert ran.returncode != 0, f"the self-test passed with: {broken}"
    assert "AssertionError" in ran.stderr, ran.stderr
