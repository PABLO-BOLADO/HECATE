"""The judge of an exam asked three times is held to what was decided of it.

`scripts/judge-asked-thrice.py` says PASSED, FAILED or VOID of an exam of the tissue asked
three times: the three gates read on the three askings together by the judge of the three
gates, untouched, and a floor in each asking (report, 23.147 and 23.148). Its self-test takes
each of those at its edge; here it is run with the rest of the tests, and each is then broken
in the source, one at a time, to see that the self-test notices.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
SCRIPT = SCRIPTS / "judge-asked-thrice.py"
BESIDE = ("judge-three-gates.py", "judge-asked-twice.py")

#: What the script does as it is written, and the same thing weakened or turned round.
BROKEN = [
    # The floor is three tasks: not four, not two, and three under is not under it.
    ("FLOOR_TASKS = 3", "FLOOR_TASKS = 4"),
    ("FLOOR_TASKS = 3", "FLOOR_TASKS = 2"),
    ("if ours < best - FLOOR_TASKS:", "if ours <= best - FLOOR_TASKS:"),
    # An asking under the floor fails the exam whatever the three say together.
    (
        'passed = whole["verdict"] == "PASSED" and counts["passes"] and not floor',
        'passed = whole["verdict"] == "PASSED" and counts["passes"]',
    ),
    # The counts summed asking by asking decide.
    (
        'passed = whole["verdict"] == "PASSED" and counts["passes"] and not floor',
        'passed = whole["verdict"] == "PASSED" and not floor',
    ),
    # The gates are read on the three together, not on each asking by itself...
    (
        'passed = whole["verdict"] == "PASSED" and counts["passes"] and not floor',
        'passed = all(a["verdict"] == "PASSED" for a in each) and counts["passes"] and not floor',
    ),
    # ...and not on the counts and the floor alone.
    (
        'passed = whole["verdict"] == "PASSED" and counts["passes"] and not floor',
        'passed = counts["passes"] and not floor',
    ),
    # The floor is held in every asking, against the best cell of that asking.
    (
        "in zip(ASKINGS, exams, strict=True):\n        by, _",
        "in list(zip(ASKINGS, exams, strict=True))[:1]:\n        by, _",
    ),
    (
        "best = max(sum(by[cell, kind].values()) for cell in cells)",
        "best = min(sum(by[cell, kind].values()) for cell in cells)",
    ),
    # ...and in every kind, the ones too small for the judge to count among them.
    (
        "for kind in sorted({kind for arm, kind in by if arm == TISSUE}):",
        "for kind in sorted({k for a, k in by if a == TISSUE and len(by[a, k]) >= 30}):",
    ),
    # A cell's failed request is settled in its own asking, before the three are joined...
    (
        "together([settled(exam) for exam in exams])",
        "together(list(exams))",
    ),
    # ...and what that hides in the three together is said from each asking.
    ("which: alone[failed_whole] for which", "which: [] for which"),
    ("given: {which: alone[given] for which", "given: {which: 0 for which"),
    # The three together are read whole: a small kind three times over counts.
    (
        '        for row in run["rows"]\n    ]\n    return {"bank"',
        '        for row in run["rows"] if row["kind"] != "small"\n    ]\n    return {"bank"',
    ),
    # A two-cell kind too small in an asking keeps the judge's count over the three.
    (
        '"passes": True,\n                "why": "too few tasks in an asking',
        '"passes": False,\n                "why": "too few tasks in an asking',
    ),
    # A file that is not an object is void, not a crash.
    ("isinstance(run, dict) and JUDGE._well_formed", "JUDGE._well_formed"),
    # How far above the router, and the share, are the sum of what each asking needs.
    (
        'over = sum(one["must_be_above_the_router_by"] for one in alone)',
        'over = joined["must_be_above_the_router_by"]',
    ),
    (
        'and joined["tissue_right"] - joined["router_right"] >= over,',
        "and True,",
    ),
    # ...and so is how far above the best single cell.
    (
        '"passes": overall["tissue_right"] >= overall["best_single_cell_right"] + margin,',
        '"passes": overall["tissue_right"] >= overall["must_be_at_least"],',
    ),
    # A void asking is not mended by the other two.
    (
        '        void.extend(f"the {which} asking: {why}" for why in alone["void_because"])',
        "        pass",
    ),
    # One asking handed in twice is not two, whichever two of the three they are.
    (
        "in itertools.combinations(named, 2):",
        "in itertools.pairwise(named):",
    ),
    (
        'void = void_because(exams, "the exam") + void_because(routers, "the router")',
        'void = void_because(exams, "the exam")',
    ),
    # The exam is three askings, not two and not four.
    (
        "if len(exams) != len(ASKINGS) or len(routers) != len(ASKINGS):",
        "if len(exams) < 2 or len(routers) < 2:",
    ),
    # The digest written is of the judge that was loaded.
    (
        '"judge_sha256": hashlib.sha256((HERE / JUDGE_FILE).read_bytes()).hexdigest(),',
        '"judge_sha256": "0" * 64,',
    ),
    # A cell that wrote nothing is read as answered and wrong only where it is said so.
    ("    if empty_is_wrong:\n        # Into a list", "    if True:\n        # Into a list"),
    ("    if empty_is_wrong:\n        # Into a list", "    if False:\n        # Into a list"),
]


def _self_test(script: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(script), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_self_test_passes_as_the_script_is_written() -> None:
    ran = _self_test(SCRIPT)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert "self-test: ok" in ran.stdout


def test_no_rule_of_the_judge_is_written_here() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    # No constant of the judge is given a value here: its rules are read, never written.
    assert "JUDGE.RULES" in source
    for constant in ("TASKS_THAT_COUNT", "TWO_CELL_SHARE", "LEVEL", "GENERATIONS", "ABOVE_THE"):
        assert constant not in source, constant


@pytest.mark.parametrize(("written", "broken"), BROKEN)
def test_a_thing_decided_and_broken_is_noticed(written: str, broken: str, tmp_path: Path) -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(written) == 1, written
    for file in BESIDE:
        shutil.copy(SCRIPTS / file, tmp_path / file)
    mutant = tmp_path / "judge-asked-thrice.py"
    mutant.write_text(source.replace(written, broken), encoding="utf-8")
    ran = _self_test(mutant)
    assert ran.returncode != 0, f"the self-test passed with: {broken}"
