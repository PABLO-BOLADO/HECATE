"""The judge of the three gates is held to its own rules by the gate of the repository.

`scripts/judge-three-gates.py` says PASSED, FAILED or VOID of an exam of the tissue, by rules
written before the exam (report, 23.90). Its self-test takes every rule at its edge; here it
is run with the rest of the tests, and each rule is then broken in the source, one at a time,
to see that the self-test notices: a judge whose test passes with a rule weakened is a judge
nobody is checking.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "judge-three-gates.py"

#: A rule as it is written in the script, and the same rule weakened or turned round.
BROKEN = [
    ("TASKS_THAT_COUNT = 30", "TASKS_THAT_COUNT = 29"),
    ("TWO_CELL_SHARE = 80", "TWO_CELL_SHARE = 78"),
    ("ABOVE_THE_ROUTER_AT_LEAST = 5", "ABOVE_THE_ROUTER_AT_LEAST = 4"),
    ("LEVEL = 0.05", "LEVEL = 0.2"),
    ("GENERATIONS_ONE_CELL = 1.2", "GENERATIONS_ONE_CELL = 1.25"),
    ("GENERATIONS_TWO_CELLS = 2.5", "GENERATIONS_TWO_CELLS = 2.55"),
    ("ABOVE_THE_BEST_CELL = 2", "ABOVE_THE_BEST_CELL = 1"),
    (
        '"passes": right(TISSUE, kind) >= right(best, kind),',
        '"passes": right(TISSUE, kind) >= right(best, kind) - 1,',
    ),
    ("and tissue_all >= best_all + margin", "and tissue_all >= best_all"),
    ("and share_by_kind(TISSUE) > best_share", "and share_by_kind(TISSUE) >= best_share"),
    ('"above_every_cell": all(p <= LEVEL', '"above_every_cell": any(p <= LEVEL'),
    ("right(TISSUE, kind) - router_right >= needed", "True"),
    (
        '"above_the_router_by_the_test": over_the_router <= LEVEL',
        '"above_the_router_by_the_test": True',
    ),
    ('"passes": spent[kind] <= most * tasks,', '"passes": True,'),
    (
        "tissue_every * tasks_every > cell_every * paid",
        "tissue_every * tasks_every >= cell_every * paid",
    ),
    (
        "per_generation_by_kind(TISSUE) > best_by_kind,",
        "per_generation_by_kind(TISSUE) >= best_by_kind,",
    ),
    ("passed = all(gate", "passed = any(gate"),
    ("and cost >= 1", "and cost >= 0"),
    ("if theirs != asked:", "if not theirs >= asked:"),
    ("failed and block in answers", "False"),
    ('            by[block][row["task"]] = True', '            by[block][row["task"]] = False'),
    ("if not cells:", "if False:"),
    ("return -(-share * of // 100)", "return share * of // 100"),
    ("and took >= 0", ""),
    ("or not _said_its_cost(row) or not _said_its_time(row)", "or not _said_its_cost(row)"),
]


def _judge() -> ModuleType:
    spec = importlib.util.spec_from_file_location("judge_three_gates", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_rules_hold_at_their_edges() -> None:
    assert _judge().self_test() == 0


def test_a_run_that_decides_nothing_shows_no_gates() -> None:
    judge = _judge()
    row = {"arm": judge.TISSUE, "kind": "joint", "task": "1", "right": True, "status": 200}
    verdict = judge.judge({"bank": "b", "seed": 1, "rows": [row]}, None)
    assert verdict["verdict"] == "VOID"
    assert "gates" not in verdict
    assert verdict["rules"] == judge.RULES


@pytest.mark.parametrize(("written", "broken"), BROKEN)
def test_a_rule_broken_is_noticed(written: str, broken: str, tmp_path: Path) -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(written) == 1, written
    mutant = tmp_path / "judge.py"
    mutant.write_text(source.replace(written, broken), encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-I", str(mutant), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode != 0, f"the self-test passed with: {broken}"
