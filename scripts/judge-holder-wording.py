"""Judges the trial of the holder's wording by rules fixed before it (report, 23.97 and 23.103).

Reads two files of `scripts/measure-coverage.py` over the same bank and seed: the arm with
the wording kept (`--new`) and the arm with the wording before it (`--old`). The criteria
are asked of the NEW arm, on the tasks of two abilities with a picture (kind `joint`) and
on their controls told in words (kind `joint-told`); the OLD arm is read the same way and
printed beside it, and decides nothing. It asks nothing of any node and changes nothing.
It says PASSED, FAILED or VOID.

As written (report, 23.84 and 23.97), each to hold:

1. the holder's reading right on eight tenths or more of the tasks with a picture;
2. the tissue right on eight tenths or more of them;
3. the tissue above the best cell alone by a paired sign test under 0.05;
4. 2.0 generations a task or fewer;
5. the relay taken on nine tenths or more;
6. the controls no more than five tasks under the best cell.

How each word is read, written before the run because the text leaves it open:

- "the holder's reading right": what the tissue kept from the holder (`relay.held`), read
  by the reader of the choosing (`read`, untouched): the figure to be read is in it, or
  the colour by its name, or a count in a word; and, as 23.97 added, a count said by a
  singular is a count (`singular`). A task whose relay was not taken, or that kept
  nothing, has no reading. The share is over ALL the tasks with a picture.
- "the best cell alone": the cell with the most right on that kind in the same file, taken
  apart for each kind, as the judge of the three gates takes it; cells level at the most
  are each the best, and the tissue has to be above every one. Right and wrong of a cell
  are that judge's too: a cell that answers none of a kind has it wrong, and one that
  answers some and fails a request is given that task as right (the doubt is never the
  tissue's).
- "a paired sign test under 0.05": the task is the pair; tasks both have right or both
  have wrong say nothing; one-sided and exact on the rest, the function of that judge.
- "generations a task": the mean over the tasks with a picture, as 23.84 counted it (the
  controls are of one cell and are not in it). An answer of the tissue that failed and
  says no cost is counted at the most any task of the kind cost in that arm.
- "the relay taken": the row carries a relay that names its holder and says the holder
  read what the question carries; a relay of another kind is not taken.
- "the controls": every task told in words, with a picture or with a learnt fact, as
  23.84 counted them (150), against the cell best at them.
- An answer of the tissue that failed is WRONG and is counted; the run is not void for it.

VOID, and nothing is said of the criteria: a file that is not well formed; a task twice;
a cell not asked every task the tissue was; the two arms not of one bank, seed, set of
cells and set of tasks; the tasks with a picture, or the controls, not those of the seed.

What this does not do, and is said with any verdict: the reader looks for the figure, the
colour or the count anywhere in what was kept, so "2 yellow squares and 3 red circles" is
read as three: it is the reader the wording was chosen with, kept for that, and it favours
a wording that lists (23.97). And it judges files: that they are of the binaries, the
pool and the bank written is checked by the script that runs the trial, by their digests.

Reported and deciding nothing: which cell held, task by task, and each holder's readings
apart; right with the figure read and right without it; the old arm; the two arms paired.

    python scripts/judge-holder-wording.py --new new.json --old old.json --facts a.json b.json
    python scripts/judge-holder-wording.py --self-test
"""

from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    if spec is None or spec.loader is None:
        raise ImportError(file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


TISSUE = "hecate"
OK = 200
PICTURE = "joint"
TOLD = "joint-told"
#: How the tissue says a holder holds what it gave: it read what the question carries.
READS = "reads"
#: The tasks of two abilities the harness makes from the seed (`--joint`).
JOINT = 150
#: One fact in so many is kept out of what the tissue is taught (`--facts-taught-every`).
TAUGHT_EVERY = 4
READ_SHARE = 80
RIGHT_SHARE = 80
LEVEL = 0.05
GENERATIONS = 2.0
RELAY_SHARE = 90
CONTROLS_UNDER = 5
RULES = {
    "holder_reading_hundredths": READ_SHARE,
    "tissue_right_hundredths": RIGHT_SHARE,
    "level": LEVEL,
    "generations": GENERATIONS,
    "relay_taken_hundredths": RELAY_SHARE,
    "controls_under_at_most": CONTROLS_UNDER,
}

WORDS = {1: "one", 2: "two", 3: "three", 4: "four"}
#: What says a count other than one, or more than one thing.
COUNTS = (
    r"\b(?:zero|no|none|not|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozen"
    r"|several|many|multiple|few|both|pair|pairs|couple|some|twice|double)\b"
)


def read(task: dict[str, Any], said: str) -> bool:
    """The reader of the first of the month, word for word as the choosing used it."""
    plain = said.replace(",", "").lower()
    if re.search(rf"(?<!\d){task['held']}(?!\d)", plain):
        return True
    if task["family"] == "seen-colour":
        named = re.search(r"The rectangle is (\w+)\.", task["told"])
        return named is not None and re.search(rf"\b{named.group(1)}\b", plain) is not None
    return re.search(rf"\b{WORDS[task['held']]}\b", plain) is not None


def singular(task: dict[str, Any], said: str) -> bool:
    """A count said by a singular is a count: where there is ONE yellow square.

    What was kept names a yellow square in the singular ("yellow square", "a square, yellow",
    "square: yellow"), names no squares in the plural, and says no figure and no word of a
    count other than one anywhere. Stricter than it might be: a figure said of another
    thing refuses it, because nothing here can tell whose figure it is.
    """
    if task["family"] != "seen-count" or task["held"] != 1:
        return False
    plain = said.replace(",", " ").lower()
    if re.search(r"\d", plain) or re.search(COUNTS, plain) or re.search(r"\bsquares\b", plain):
        return False
    return (
        re.search(r"\byellow\W+(?:\w+\W+)?square\b", plain) is not None
        or re.search(r"\bsquare\W+(?:\w+\W+){0,3}yellow\b", plain) is not None
    )


def reading(task: dict[str, Any], said: str) -> bool:
    return read(task, said) or singular(task, said)


def tasks_of(seed: int, facts: list[str], cells: Any) -> list[dict[str, Any]]:
    """The tasks of two abilities of a seed, as the harness makes them."""
    known = [
        fact
        for path in facts
        for index, fact in enumerate(json.loads(Path(path).read_text(encoding="utf-8")))
        if index % TAUGHT_EVERY
    ]
    return list(cells.joint_tasks(seed, JOINT, known))


def _number(name: str) -> int:
    return int(name.rsplit("-", 1)[1])


def void_because(run: Any, made: list[dict[str, Any]], gates: Any) -> list[str]:
    """Why a file cannot be judged; empty when it can."""
    if not isinstance(run, dict) or not gates._well_formed(run.get("rows")):  # noqa: SLF001
        return ["the file is not a run of the measurement"]
    why = []
    seen: set[tuple[str, str, str]] = set()
    asked: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for row in run["rows"]:
        key = (row["arm"], row["kind"], row["task"])
        if key in seen:
            why.append(f"asked twice: {key}")
        seen.add(key)
        asked[(row["arm"], row["kind"])].add(row["task"])
    arms = sorted({arm for arm, _ in asked})
    if TISSUE not in arms or len(arms) < 2:
        return [*why, "the tissue, or every cell, is missing"]
    for kind in (PICTURE, TOLD):
        ours = asked.get((TISSUE, kind), set())
        if not ours:
            why.append(f"the tissue was asked no task of {kind}")
        why.extend(
            f"{arm} was not asked the tasks of {kind} the tissue was"
            for arm in arms
            if asked.get((arm, kind), set()) != ours
        )
    expected = {
        f"{PICTURE}-{task['family']}-{index:03d}"
        for index, task in enumerate(made)
        if task.get("picture") is not None
    }
    if asked.get((TISSUE, PICTURE), set()) != expected:
        why.append("the tasks with a picture are not those of the seed")
    # Every task of two abilities has its control, with a picture or with a learnt fact.
    controls = {f"{TOLD}-{task['family']}-{index:03d}" for index, task in enumerate(made)}
    if asked.get((TISSUE, TOLD), set()) != controls:
        why.append("the controls are not those of the seed")
    return why


def arm(  # noqa: PLR0915
    run: dict[str, Any], made: list[dict[str, Any]], gates: Any
) -> dict[str, Any]:
    """One arm against the six criteria, and what is reported beside them."""
    table, given = gates._right(run["rows"])  # noqa: SLF001
    cells = sorted({who for who, _ in table if who != TISSUE})
    rows = {
        row["task"]: row for row in run["rows"] if row["arm"] == TISSUE and row["kind"] == PICTURE
    }
    # The tissue's own failed answers are wrong, whatever the row says.
    ours = {name: row["status"] == OK and row["right"] for name, row in rows.items()}
    n = len(rows)

    def best(kind: str) -> tuple[str, dict[str, bool]]:
        who = max(cells, key=lambda cell: sum(table[(cell, kind)].values()))
        return who, table[(who, kind)]

    said_cost = [
        row["generations"]
        for row in rows.values()
        if gates._said_its_cost(row)  # noqa: SLF001
    ]
    dearest = max(said_cost, default=0)
    lines = []
    cut: collections.Counter[tuple[bool, bool]] = collections.Counter()
    holders: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    generations = 0
    failed = uncosted = relay_n = 0
    for name in sorted(rows):
        row = rows[name]
        task = made[_number(name)]
        relay = row.get("relay") if isinstance(row.get("relay"), dict) else {}
        holder = relay.get("holder") if isinstance(relay.get("holder"), dict) else {}
        held_by = " ".join(str(holder[name]) for name in ("node", "model") if holder.get(name))
        # Taken by a cell that READS what the question carries: a relay of another kind
        # is not the relay of a task with a picture.
        taken = bool(held_by) and relay.get("holds") == READS
        held = str(relay.get("held") or "")
        was_read = taken and reading(task, held)
        failed += row["status"] != OK
        if gates._said_its_cost(row):  # noqa: SLF001
            cost = row["generations"]
        else:
            cost = dearest
            uncosted += 1
        generations += cost
        relay_n += taken
        cut[was_read, ours[name]] += 1
        if taken:
            holders[str(held_by)][0] += 1
            holders[str(held_by)][1] += was_read
        lines.append(
            {
                "task": name,
                "holder": held_by,
                "read": was_read,
                "right": ours[name],
                "generations": cost,
                "held": held,
            }
        )
    read_n = cut[True, True] + cut[True, False]
    right_n = cut[True, True] + cut[False, True]
    who, theirs = best(PICTURE)
    # Cells level at the most right are each the best cell: the tissue is above every one,
    # and what is printed is the one it is least above.
    most = sum(theirs.values())
    level = [cell for cell in cells if sum(table[(cell, PICTURE)].values()) == most]
    only_ours, only_theirs, p = 0, 0, 0.0
    for cell in level:
        pair = gates._pairs(ours, table[(cell, PICTURE)])  # noqa: SLF001
        chance = gates.above(*pair)
        if chance >= p:
            who, (only_ours, only_theirs), p = cell, pair, chance
    told_ours = sum(
        row["status"] == OK and row["right"]
        for row in run["rows"]
        if row["arm"] == TISSUE and row["kind"] == TOLD
    )
    told_failed = sum(
        row["status"] != OK for row in run["rows"] if row["arm"] == TISSUE and row["kind"] == TOLD
    )
    told_who, told_theirs = best(TOLD)
    told_best = sum(told_theirs.values())
    # A kind where every answer failed and none said its cost cannot hold the fourth.
    costed = dearest >= 1
    criteria = {
        "holder_reading": {"right": read_n, "of": n, "passes": read_n * 100 >= READ_SHARE * n},
        "tissue_right": {"right": right_n, "of": n, "passes": right_n * 100 >= RIGHT_SHARE * n},
        "above_the_best_cell": {
            "best_cell": who,
            "best_cell_right": most,
            "cells_level_at_the_best": len(level),
            "only_the_tissue": only_ours,
            "only_the_cell": only_theirs,
            "p": p,
            "passes": p < LEVEL,
        },
        "generations": {
            "a_task": round(generations / n, 4),
            "answers_that_said_no_cost": uncosted,
            "passes": costed and generations <= GENERATIONS * n,
        },
        "relay_taken": {"taken": relay_n, "of": n, "passes": relay_n * 100 >= RELAY_SHARE * n},
        "controls": {
            "tissue": told_ours,
            "best_cell": told_who,
            "best_cell_right": told_best,
            "of": len(told_theirs),
            "passes": told_ours >= told_best - CONTROLS_UNDER,
        },
    }
    families = {}
    for family in ("seen-count", "seen-colour"):
        mine = [line for line in lines if made[_number(line["task"])]["family"] == family]
        families[family] = {
            "tasks": len(mine),
            "read": sum(line["read"] for line in mine),
            "right": sum(line["right"] for line in mine),
        }
    return {
        "tasks": n,
        "criteria": criteria,
        "passes": all(c["passes"] for c in criteria.values()),
        "reported": {
            "answers_of_the_tissue_that_failed": failed,
            "answers_of_the_tissue_that_failed_in_the_controls": told_failed,
            "cell_requests_given_as_right_in_the_whole_file": given,
            "right_with_the_figure_read": [cut[True, True], read_n],
            "right_without_it": [cut[False, True], n - read_n],
            "by_holder": {h: {"held": a, "read": b} for h, (a, b) in sorted(holders.items())},
            "by_family": families,
        },
        "task_by_task": lines,
    }


def paired(new: dict[str, Any], old: dict[str, Any], field: str, gates: Any) -> dict[str, Any]:
    """The two arms on the same tasks: what only one of them has."""
    ours = {line["task"]: bool(line[field]) for line in new["task_by_task"]}
    theirs = {line["task"]: bool(line[field]) for line in old["task_by_task"]}
    only_new, only_old = gates._pairs(ours, theirs)  # noqa: SLF001
    return {
        "only_the_new": only_new,
        "only_the_old": only_old,
        "p_new_above_old": gates.above(only_new, only_old),
    }


def judge(new: Any, old: Any, made: list[dict[str, Any]], seed: int, gates: Any) -> dict[str, Any]:
    """The verdict of the trial: of the new arm, with the old one beside it."""
    verdict: dict[str, Any] = {"rules": RULES, "seed": seed}
    why = [f"new: {reason}" for reason in void_because(new, made, gates)]
    why += [f"old: {reason}" for reason in void_because(old, made, gates)]
    if not why:
        for name in ("seed", "bank", "tasks_at_once"):
            if new.get(name) != old.get(name):
                why.append(f"the arms differ in {name}")
        if new.get("seed") != seed:
            why.append("not the seed written")

        def asked(run: dict[str, Any]) -> set[tuple[str, str, str]]:
            return {(row["arm"], row["kind"], row["task"]) for row in run["rows"]}

        if asked(new) != asked(old):
            why.append("the arms were not asked the same tasks of the same cells")
    if why:
        return {**verdict, "verdict": "VOID", "void_because": why}
    verdict["bank"] = new.get("bank")
    verdict["new"] = arm(new, made, gates)
    verdict["old"] = arm(old, made, gates)
    verdict["new_against_old"] = {
        "reading": paired(verdict["new"], verdict["old"], "read", gates),
        "right": paired(verdict["new"], verdict["old"], "right", gates),
    }
    verdict["verdict"] = "PASSED" if verdict["new"]["passes"] else "FAILED"
    return verdict


def _made_for_the_test() -> list[dict[str, Any]]:
    made = []
    for index in range(20):
        if index % 2:
            made.append(
                {
                    "family": "seen-colour",
                    "held": 7,
                    "told": "The rectangle is red. x",
                    "picture": b"p",
                }
            )
        else:
            made.append(
                {"family": "seen-count", "held": 1 + index % 4, "told": "", "picture": b"p"}
            )
    return made


def _run_for_the_test(made: list[dict[str, Any]], **change: Any) -> dict[str, Any]:
    """A run that passes: the tissue right on all, two generations, the cells right on none."""
    rows: list[dict[str, Any]] = []
    for index, task in enumerate(made):
        name = f"{task['family']}-{index:03d}"
        held = (
            "red rectangle" if task["family"] == "seen-colour" else f"{task['held']} yellow squares"
        )
        rows.append(
            {
                "arm": TISSUE,
                "kind": PICTURE,
                "task": f"{PICTURE}-{name}",
                "right": True,
                "status": OK,
                "seconds": 1.0,
                "generations": 2,
                "relay": {"held": held, "holds": READS, "holder": {"node": "eyes", "model": "m"}},
            }
        )
        rows.append(
            {
                "arm": TISSUE,
                "kind": TOLD,
                "task": f"{TOLD}-{name}",
                "right": True,
                "status": OK,
                "seconds": 1.0,
                "generations": 1,
            }
        )
        for cell in ("a", "b"):
            rows.append(
                {
                    "arm": cell,
                    "kind": PICTURE,
                    "task": f"{PICTURE}-{name}",
                    "right": False,
                    "status": OK,
                    "seconds": 1.0,
                }
            )
            rows.append(
                {
                    "arm": cell,
                    "kind": TOLD,
                    "task": f"{TOLD}-{name}",
                    "right": True,
                    "status": OK,
                    "seconds": 1.0,
                }
            )
    run = {"seed": 1, "bank": "b", "tasks_at_once": 4, "rows": rows}
    for row in rows:
        ours = row["arm"] == TISSUE and row["kind"] == change.get("kind", PICTURE)
        if ours and _number(row["task"]) < change.get("first", 0):
            row.update(change.get("row", {}))
            if "relay" in change:
                row["relay"] = change["relay"]
    return run


def self_test() -> int:  # noqa: PLR0912, PLR0915
    """Every way a run can miss what was written, and the readings of the reader."""
    gates = _load("gates", "judge-three-gates.py")
    count1 = {"family": "seen-count", "held": 1, "told": ""}
    count3 = {"family": "seen-count", "held": 3, "told": ""}
    colour = {"family": "seen-colour", "held": 7, "told": "The rectangle is red. x"}
    for said in (
        "Yellow square",
        "a yellow square",
        "- square: yellow",
        "A square, yellow.",
        "yellow, small square",
    ):
        assert reading(count1, said), said
    for said in (
        "yellow squares",
        "two yellow squares",
        "yellow square, 2 red circles",
        "",
        " ",
        "a yellow circle",
        "a yellow square and eleven red circles",
        "not a yellow square",
        "a dozen things, a yellow square",
        "no yellow square",
        "some yellow square",
    ):
        assert not reading(count1, said), said
    assert not reading(count3, "yellow square")
    assert reading(count3, "three yellow squares")
    assert reading(count3, "3 yellow")
    assert not reading(count3, "13 squares")
    assert reading(colour, "a red rectangle")
    assert reading(colour, "it is 7")
    assert not reading(colour, "blue, 17")

    made = _made_for_the_test()

    def verdict(new: dict[str, Any], old: dict[str, Any] | None = None) -> dict[str, Any]:
        return judge(new, old or _run_for_the_test(made), made, 1, gates)

    good = verdict(_run_for_the_test(made))
    assert good["verdict"] == "PASSED", good
    assert good["new"]["criteria"]["generations"]["a_task"] == 2.0

    def fails(which: str, **change: Any) -> dict[str, Any]:
        got = verdict(_run_for_the_test(made, **change))
        assert got["verdict"] == "FAILED", (which, got)
        failing = [name for name, c in got["new"]["criteria"].items() if not c["passes"]]
        assert which in failing, (which, failing)
        return got

    # 1 · the reading: 16 of 20 holds, 15 does not; a relay that kept nothing is not read.
    nothing = {"held": "", "holds": READS, "holder": {"node": "eyes"}}
    assert verdict(_run_for_the_test(made, first=4, relay=nothing))["verdict"] == "PASSED"
    assert fails("holder_reading", first=5, relay=nothing)["new"]["criteria"]["relay_taken"][
        "passes"
    ]
    # 2 · right: 16 of 20 holds, 15 does not; a failed answer is wrong though it says right.
    assert verdict(_run_for_the_test(made, first=4, row={"right": False}))["verdict"] == "PASSED"
    fails("tissue_right", first=5, row={"right": False})
    lost = _run_for_the_test(made, first=5, row={"status": 502})
    assert not gates._well_formed(lost["rows"])  # noqa: SLF001
    assert verdict(lost)["verdict"] == "VOID"
    fails("tissue_right", first=5, row={"status": 502, "right": False})
    # 3 · above the best cell: a cell right where the tissue is takes the test away.
    level = _run_for_the_test(made)
    for row in level["rows"]:
        if row["arm"] == "a" and row["kind"] == PICTURE:
            row["right"] = True
    got = verdict(level)
    assert got["verdict"] == "FAILED", got
    assert not got["new"]["criteria"]["above_the_best_cell"]["passes"]
    # ... and at its edge: five tasks only the tissue has is under 0.05 (1 in 32), four is
    # not (1 in 16), with the tissue right on every task both times.
    for cell_right, holds in ((15, True), (16, False)):
        edge = _run_for_the_test(made)
        for row in edge["rows"]:
            if row["arm"] == "a" and row["kind"] == PICTURE:
                row["right"] = _number(row["task"]) < cell_right
        got = verdict(edge)
        assert got["new"]["criteria"]["above_the_best_cell"]["passes"] is holds, cell_right
        assert (got["verdict"] == "PASSED") is holds, cell_right
    # ... and two cells level at the best: the tissue is above one of them (five tasks
    # to none) and not above the other (nine to four), and that is not above the best.
    tied = _run_for_the_test(made, first=20, row={"right": False})
    for row in tied["rows"]:
        number = _number(row["task"])
        if row["kind"] != PICTURE:
            continue
        if row["arm"] == TISSUE:
            row["right"] = number < 16
        elif row["arm"] == "a":
            row["right"] = number < 11
        else:
            row["right"] = number >= 9
    got = verdict(tied)["new"]["criteria"]["above_the_best_cell"]
    assert (got["cells_level_at_the_best"], got["best_cell"], got["passes"]) == (2, "b", False), got
    assert (got["only_the_tissue"], got["only_the_cell"]) == (9, 4), got
    # 4 · generations: one task at three is over 2.0; a failed answer with no cost counts
    # the dearest and never nothing.
    fails("generations", first=1, row={"generations": 3})
    free = fails("tissue_right", first=5, row={"status": 502, "right": False, "generations": None})
    assert free["new"]["criteria"]["generations"]["a_task"] == 2.0
    assert free["new"]["criteria"]["generations"]["answers_that_said_no_cost"] == 5
    # 5 · the relay: 18 of 20 holds, 17 does not; a relay with no holder is not taken.
    assert verdict(_run_for_the_test(made, first=2, relay=None))["new"]["criteria"]["relay_taken"][
        "passes"
    ]
    fails("relay_taken", first=3, relay={"held": "3", "holds": READS, "holder": {}})
    # ... and a relay by a cell that knows, not one that reads, is not the relay of a picture.
    knows = {"held": "3", "holds": "knows", "holder": {"node": "learnt"}}
    fails("relay_taken", first=3, relay=knows)
    # 6 · the controls: five under holds, six does not.
    assert (
        verdict(_run_for_the_test(made, kind=TOLD, first=5, row={"right": False}))["verdict"]
        == "PASSED"
    )
    fails("controls", kind=TOLD, first=6, row={"right": False})
    # VOID · a cell asked fewer, a task twice, a control missing, other tasks, arms apart.
    # Each spoiled alike in BOTH arms, so that it is the rule named that notices and not
    # the two arms differing.
    spoils = {
        "fewer": lambda r: r["arm"] == "b" and r["kind"] == PICTURE and r["task"].endswith("-003"),
        "control": lambda r: r["kind"] == TOLD and r["task"].endswith("-004"),
        "seed": lambda r: r["kind"] == PICTURE and r["task"].endswith("-019"),
    }
    for spoil, out in spoils.items():
        both_arms = []
        for _ in range(2):
            run = _run_for_the_test(made)
            run["rows"] = [r for r in run["rows"] if not out(r)]
            both_arms.append(run)
        got = verdict(*both_arms)
        assert got["verdict"] == "VOID", spoil
        assert not any("arms" in reason for reason in got["void_because"]), got
    for spoil in ("twice", "arms", "cells"):
        run = _run_for_the_test(made)
        old = _run_for_the_test(made)
        if spoil == "twice":
            run["rows"].append(dict(run["rows"][0]))
            old["rows"].append(dict(old["rows"][0]))
        elif spoil == "arms":
            old["bank"] = "another"
        else:
            old["rows"] = [r for r in old["rows"] if r["arm"] != "b"]
        assert verdict(run, old)["verdict"] == "VOID", spoil
    assert verdict({"rows": "none"})["verdict"] == "VOID"
    # The old arm decides nothing: a new arm that passes beside an old one that fails.
    poor = _run_for_the_test(made, first=20, row={"right": False})
    both = verdict(_run_for_the_test(made), poor)
    assert both["verdict"] == "PASSED"
    assert not both["old"]["passes"]
    assert both["new_against_old"]["right"]["only_the_new"] == 20
    print("judge-holder-wording self-test: ok")
    return 0


def main() -> int:
    """Judge two arms, or test the judge."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--new", help="the file of the arm with the wording kept")
    parser.add_argument("--old", help="the file of the arm with the wording before it")
    parser.add_argument("--facts", nargs="*", default=[], help="the facts the run was given")
    parser.add_argument("--seed", type=int, help="the seed written for the trial")
    parser.add_argument("--out", help="where the verdict is written whole")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.new or not args.old or args.seed is None:
        parser.error("both arms and the seed written are needed: --new, --old, --seed")
    gates = _load("gates", "judge-three-gates.py")
    cells = _load("cells", "measure-cells.py")
    made = tasks_of(args.seed, args.facts, cells)
    new = json.loads(Path(args.new).read_text(encoding="utf-8"))
    old = json.loads(Path(args.old).read_text(encoding="utf-8"))
    verdict = judge(new, old, made, args.seed, gates)
    if args.out:
        Path(args.out).write_text(
            json.dumps(verdict, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    print("the holder's wording:", verdict["verdict"])
    for reason in verdict.get("void_because", []):
        print("   void:", reason)
    for which in ("new", "old"):
        if which not in verdict:
            continue
        note = "decides" if which == "new" else "decides nothing"
        print(f"-- {which} ({note}): tasks with a picture {verdict[which]['tasks']}")
        for name, c in verdict[which]["criteria"].items():
            said = ", ".join(f"{k} {v}" for k, v in c.items() if k != "passes")
            print(f"   {'holds' if c['passes'] else 'FAILS':5} {name}: {said}")
        print("   reported:", json.dumps(verdict[which]["reported"]))
    if "new_against_old" in verdict:
        print("-- new against old, same tasks:", json.dumps(verdict["new_against_old"]))
    return 0 if verdict["verdict"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
