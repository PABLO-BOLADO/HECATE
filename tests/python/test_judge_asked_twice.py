"""The judge of an exam asked twice is held to what was decided of it.

`scripts/judge-asked-twice.py` says PASSED, FAILED or VOID of an exam of the tissue asked
twice: each asking judged by itself by the judge of the three gates, untouched, and both have
to pass (report, 23.112). Its self-test takes each of those at its edge; here it is run with
the rest of the tests, and each is then broken in the source, one at a time, to see that the
self-test notices.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
SCRIPT = SCRIPTS / "judge-asked-twice.py"

#: What the script does as it is written, and the same thing weakened or turned round.
BROKEN = [
    # One asking that passes is not the exam passed.
    (
        'if all(a["verdict"] == "PASSED" for a in each)',
        'if any(a["verdict"] == "PASSED" for a in each)',
    ),
    # The two askings read as one file decide nothing.
    (
        '{"verdict": "PASSED" if all(a["verdict"] == "PASSED" for a in each) else "FAILED"}',
        '{"verdict": JUDGE.judge(joined(exams), joined(routers))["verdict"]}',
    ),
    # A void asking is not mended by the other.
    ('void.extend(f"the {which} asking: {why}" for why in alone["void_because"])', "pass"),
    # One asking handed in twice is not two.
    (
        "    if _same_answers(first, second):\n        why.append(",
        "    if False:\n        why.append(",
    ),
    # ...whatever way its times are spelt.
    (
        "    return said(one) == said(other)",
        '    return json.dumps(one["rows"]) == json.dumps(other["rows"])',
    ),
    # The digest written is of the judge that was loaded.
    ('"judge_sha256": digest,', '"judge_sha256": "0" * 64,'),
    # ...nor is it two when one copy has its rows already read as answers of nothing.
    (
        "        if _same_answers(first, second):\n            return verdict",
        "        if False:\n            return verdict",
    ),
    # Two askings are of one bank and one seed, and somebody wrote which.
    (
        "if first.get(name) is None or first.get(name) != second.get(name)",
        "if first.get(name) != second.get(name)",
    ),
    ('for name in ("bank", "seed")', 'for name in ("bank",)'),
    ("if _tasks(first) != _tasks(second):", "if not _tasks(first) >= _tasks(second):"),
    (
        'void = void_because(exams, "the exam") + void_because(routers, "the router")',
        'void = void_because(exams, "the exam")',
    ),
    (
        """        routers[0].get("seed"),
    ):
        void.append(""",
        """        routers[0].get("seed"),
    ) and False:
        void.append(""",
    ),
    # A cell that wrote nothing is read so only when asked, only for a cell, only for that.
    ("    if empty_is_wrong:\n        # Into", "    if True:\n        # Into"),
    (
        'row["arm"] != JUDGE.TISSUE\n            and row["status"]',
        'True\n            and row["status"]',
    ),
    ('and WROTE_NOTHING.search(str(row.get("error") or "")) is not None', ""),
    # The words are the node's, whole: a text that ends like them is not them.
    (
        'r"the model used its [0-9]+ tokens and did not answer"',
        'r"tokens and did not answer"',
    ),
    # What the caller handed in is left as it was.
    ("        exams = [first, second]\n", "        exams[:] = [first, second]\n"),
    (
        'rows.append(row | {"status": OK, "right": False} if wrote_nothing else row)',
        "rows.append(row)",
    ),
    (
        'row | {"status": OK, "right": False} if wrote_nothing',
        'row | {"status": OK, "right": True} if wrote_nothing',
    ),
    # What is counted beside the verdict is counted right.
    (
        'count["right_then_wrong"] += one["right"] and not other["right"]',
        'count["right_then_wrong"] += 0',
    ),
    (
        'count["wrong_then_right"] += other["right"] and not one["right"]',
        'count["wrong_then_right"] += 0',
    ),
    ('return run | {"rows": rows}, read', 'run["rows"][:] = rows\n    return run, read'),
]


def test_what_was_decided_holds_at_its_edges() -> None:
    ran = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr


def test_the_judge_it_hands_to_is_the_one_beside_it_untouched() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert 'JUDGE_FILE = "judge-three-gates.py"' in source
    # No constant of the judge is given a value here: its rules are read, never written.
    assert "JUDGE.RULES" in source
    for constant in ("TASKS_THAT_COUNT", "TWO_CELL_SHARE", "LEVEL", "GENERATIONS", "ABOVE_THE"):
        assert constant not in source, constant


@pytest.mark.parametrize(("written", "broken"), BROKEN)
def test_a_thing_decided_and_broken_is_noticed(written: str, broken: str, tmp_path: Path) -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(written) == 1, written
    shutil.copy(SCRIPTS / "judge-three-gates.py", tmp_path / "judge-three-gates.py")
    mutant = tmp_path / "judge-asked-twice.py"
    mutant.write_text(source.replace(written, broken), encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-I", str(mutant), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode != 0, f"the self-test passed with: {broken}"
