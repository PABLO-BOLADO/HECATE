"""The judge of the holder's wording is held to its own rules by the gate of the repository.

`scripts/judge-holder-wording.py` says PASSED, FAILED or VOID of the trial of the wording a
cell that reads a picture is asked (report, 23.97 and 23.103), by rules written before the
trial. Its self-test takes every rule at its edge; here it is run with the rest of the
tests, and each rule is then broken in the source, one at a time, to see that the self-test
notices.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
SCRIPT = SCRIPTS / "judge-holder-wording.py"

#: A rule as it is written in the script, and the same rule weakened or turned round.
BROKEN = [
    ("READ_SHARE = 80", "READ_SHARE = 75"),
    ("RIGHT_SHARE = 80", "RIGHT_SHARE = 75"),
    ("LEVEL = 0.05", "LEVEL = 0.07"),
    ("GENERATIONS = 2.0", "GENERATIONS = 2.1"),
    ("RELAY_SHARE = 90", "RELAY_SHARE = 85"),
    ("CONTROLS_UNDER = 5", "CONTROLS_UNDER = 6"),
    ('"passes": p < LEVEL,', '"passes": True,'),
    ("cost = dearest", "cost = 0"),
    ("taken = bool(held_by) and", "taken = True or"),
    (' and relay.get("holds") == READS', ""),
    ("return read(task, said) or singular(task, said)", "return read(task, said)"),
    ("if asked.get((arm, kind), set()) != ours", "if False"),
    ("if key in seen:", "if False:"),
    ("if asked(new) != asked(old):", "if False:"),
    ("if asked.get((TISSUE, PICTURE), set()) != expected:", "if False:"),
    ("if asked.get((TISSUE, TOLD), set()) != controls:", "if False:"),
    ("for cell in level:", "for cell in level[:1]:"),
    ("|eleven|twelve", ""),
    ("zero|no|none|not|two", "zero|no|none|two"),
    ('"passes": all(c["passes"] for c in criteria.values()),', '"passes": True,'),
    ('if verdict["new"]["passes"] else', 'if verdict["old"]["passes"] else'),
    ("if new.get(name) != old.get(name):", "if False:"),
]


def _judge() -> ModuleType:
    spec = importlib.util.spec_from_file_location("judge_holder_wording", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_rules_hold_at_their_edges() -> None:
    assert _judge().self_test() == 0


@pytest.mark.parametrize(("written", "broken"), BROKEN)
def test_a_rule_broken_is_noticed(written: str, broken: str, tmp_path: Path) -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(written) == 1, written
    # The judge reads right and wrong with the judge of the three gates, which lives beside it.
    shutil.copy(SCRIPTS / "judge-three-gates.py", tmp_path / "judge-three-gates.py")
    mutant = tmp_path / "judge-holder-wording.py"
    mutant.write_text(source.replace(written, broken), encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-I", str(mutant), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode != 0, f"the self-test passed with: {broken}"
