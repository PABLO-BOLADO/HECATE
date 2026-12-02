"""Judges one exam of the tissue against the three gates, by rules written before it is run.

The exam is a run of `scripts/measure-coverage.py`: a bank never asked, every task put to the
tissue and to every cell alone through the binary. This script reads that file, and the file
of the same bank asked with the hand-on between cells switched off (the tissue then sends
each task to one cell: "the router"), and says PASSED, FAILED or VOID. It asks nothing of any
node and changes nothing.

The rules were decided on 2026-12-02 by four voices, each apart, before the exam they judge
(report, 23.90); where the four differed the majority is taken, and where there was none,
the stricter of the two middle positions. They are constants here on purpose: a rule changed
after a run is a different exam, and the file of an exam says which rules judged it.

What is read strictly, so that a file with a hole in it cannot pass:

- every arm is asked the same tasks, each once: a task twice, a cell asked fewer, a kind asked
  of the cells and not of the tissue, and the run is VOID;
- a cell that answers none of a kind cannot do it and has it wrong (the rule); a cell that
  answers some of a kind and fails a request in it is given that task as RIGHT, because what
  it would have said is not known and the doubt is never the tissue's;
- an answer of the tissue, or of the router, that failed or does not say a whole number of
  generations of one or more, and the run is VOID;
- "generations a task" is the mean over the tasks of a kind (1.2 cannot be any one task's);
- "the best single cell" is taken apart for each comparison: the tissue has to be above the
  cell that is best at that count, not above one cell chosen once.

    python scripts/judge-three-gates.py --exam run.json --router run-relay-off.json
    python scripts/judge-three-gates.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

TISSUE = "hecate"
OK = 200
#: What a cell answers to a task it says it cannot do.
CANNOT = 422

#: The kinds of task no single cell can do: they need what two cells have.
TWO_CELL_KINDS = ("joint", "joint-fact")

#: A kind with fewer tasks decides nothing: it is reported and not counted.
TASKS_THAT_COUNT = 30
#: Gate 2: the share of a two-cell kind the tissue has right, in hundredths.
TWO_CELL_SHARE = 80
#: Gate 2: how far above the router, in hundredths of the tasks of the kind, and never under
#: `ABOVE_THE_ROUTER_AT_LEAST` tasks.
ABOVE_THE_ROUTER = 10
ABOVE_THE_ROUTER_AT_LEAST = 5
#: The level of the one-sided exact test on the tasks two arms answer differently.
LEVEL = 0.05
#: Gate 3: generations a task where one cell suffices, each kind by itself.
GENERATIONS_ONE_CELL = 1.2
#: Gate 3: generations a task where two cells are needed.
GENERATIONS_TWO_CELLS = 2.5
#: Gate 1: the tissue's right answers over the best single cell's, in hundredths of all tasks.
ABOVE_THE_BEST_CELL = 2

RULES = {
    "tasks_that_count": TASKS_THAT_COUNT,
    "two_cell_kinds": list(TWO_CELL_KINDS),
    "two_cell_share_hundredths": TWO_CELL_SHARE,
    "above_the_router_hundredths": ABOVE_THE_ROUTER,
    "above_the_router_at_least": ABOVE_THE_ROUTER_AT_LEAST,
    "level": LEVEL,
    "generations_one_cell": GENERATIONS_ONE_CELL,
    "generations_two_cells": GENERATIONS_TWO_CELLS,
    "above_the_best_cell_hundredths": ABOVE_THE_BEST_CELL,
}

Table = dict[tuple[str, str], dict[str, bool]]


def hundredths(share: int, of: int) -> int:
    """So many hundredths of a count, rounded up, in whole numbers: no fraction is ever kept."""
    return -(-share * of // 100)


def above(only_ours: int, only_theirs: int) -> float:
    """The chance of so many tasks only we have right, of those the two arms answer differently.

    One-sided and exact: small when we are above them. With no task answered differently
    nothing is shown, and it is 1.
    """
    differ = only_ours + only_theirs
    if differ == 0:
        return 1.0
    return sum(math.comb(differ, i) for i in range(only_ours, differ + 1)) / 2**differ


def _said_its_cost(row: dict[str, Any]) -> bool:
    """A whole number of generations, one or more: an answer was generated at least once."""
    cost = row.get("generations")
    return isinstance(cost, int) and not isinstance(cost, bool) and cost >= 1


def _said_its_time(row: dict[str, Any]) -> bool:
    """Seconds that are a number, not negative: they decide nothing and are still owed."""
    took = row.get("seconds")
    return (
        isinstance(took, (int, float))
        and not isinstance(took, bool)
        and math.isfinite(took)
        and took >= 0
    )


def _well_formed(rows: Any) -> bool:
    return isinstance(rows, list) and all(
        isinstance(row, dict)
        and all(isinstance(row.get(name), str) for name in ("arm", "kind", "task"))
        and isinstance(row.get("right"), bool)
        and isinstance(row.get("status"), int)
        and not isinstance(row.get("status"), bool)
        # Right without an answer is not a thing a run of the measurement writes.
        and (row["status"] == OK or not row["right"])
        for row in rows
    )


def _right(rows: list[dict[str, Any]]) -> tuple[Table, int]:
    """Right or wrong, by arm and kind and then by task; and the cell requests given as right.

    A cell that fails a request in a kind it otherwise answers is given the task: the doubt
    is the cell's. A cell that answers none of a kind has it wrong: it cannot do it.
    """
    by: Table = {}
    answers: set[tuple[str, str]] = set()
    for row in rows:
        by.setdefault((row["arm"], row["kind"]), {})[row["task"]] = row["right"]
        if row.get("status") == OK:
            answers.add((row["arm"], row["kind"]))
    given = 0
    for row in rows:
        block = (row["arm"], row["kind"])
        failed = row.get("status") not in (OK, CANNOT)
        if row["arm"] != TISSUE and failed and block in answers:
            by[block][row["task"]] = True
            given += 1
    return by, given


def _pairs(ours: dict[str, bool], theirs: dict[str, bool]) -> tuple[int, int]:
    """Tasks only we have right, and tasks only they have, over our tasks."""
    only_ours = sum(right and not theirs[task] for task, right in ours.items())
    only_theirs = sum(theirs[task] and not right for task, right in ours.items())
    return only_ours, only_theirs


def void_because(exam: dict[str, Any], router: dict[str, Any] | None) -> list[str]:  # noqa: PLR0912
    """Why the run decides nothing, if it does not: a void run is not a pass."""
    rows = exam.get("rows")
    if not _well_formed(rows):
        return ["the file of the exam is not rows of arm, kind, task, status and right or wrong"]
    ours = [row for row in rows if row["arm"] == TISSUE]
    if not ours:
        return ["the tissue was not asked"]
    why = []
    if len({(row["arm"], row["kind"], row["task"]) for row in rows}) != len(rows):
        why.append("a task was asked twice of one arm")
    failed = [row for row in ours if row.get("status") != OK]
    if failed:
        why.append(f"{len(failed)} requests to the tissue did not end in an answer")
    uncounted = [row for row in ours if not _said_its_cost(row)]
    if uncounted:
        why.append(f"{len(uncounted)} answers of the tissue do not say what they cost")
    untimed = [row for row in ours if not _said_its_time(row)]
    if untimed:
        why.append(f"{len(untimed)} answers of the tissue do not say how long they took")
    asked = {(row["kind"], row["task"]) for row in ours}
    why.extend(
        f"no task of the kind {kind} was asked"
        for kind in TWO_CELL_KINDS
        if not any(row["kind"] == kind for row in ours)
    )
    cells = sorted({row["arm"] for row in rows} - {TISSUE})
    if not cells:
        why.append("no cell was asked alone")
    for cell in cells:
        theirs = {(row["kind"], row["task"]) for row in rows if row["arm"] == cell}
        if theirs != asked:
            why.append(f"{cell} was not asked the tasks the tissue was asked")
    if router is None:
        why.append("the same bank was not asked with the hand-on switched off")
        return why
    routed = router.get("rows")
    if not _well_formed(routed):
        why.append(
            "the file of the router is not rows of arm, kind, task, status and right or wrong"
        )
        return why
    if any(row["arm"] != TISSUE for row in routed):
        why.append("the file of the router holds answers that are not the tissue's")
    theirs_rows = [row for row in routed if row["arm"] == TISSUE]
    if len({(row["kind"], row["task"]) for row in theirs_rows}) != len(theirs_rows):
        why.append("a task was asked twice of the router")
    if {(row["kind"], row["task"]) for row in theirs_rows} != asked:
        why.append("the router was not asked the tasks the tissue was asked")
    bad = [
        row
        for row in theirs_rows
        if row.get("status") != OK or not _said_its_cost(row) or not _said_its_time(row)
    ]
    if bad:
        why.append(f"{len(bad)} answers of the router failed or do not say what they cost")
    if (exam.get("bank"), exam.get("seed")) != (router.get("bank"), router.get("seed")):
        why.append("the router was asked another bank or another seed")
    if exam.get("bank") is None or exam.get("seed") is None:
        why.append("the exam does not say its bank and its seed")
    return why


def _took(seconds: list[float]) -> tuple[float | None, float | None]:
    """The median and the 95th of a hundred, by the nearest rank; nothing where none is said."""
    if not seconds:
        return None, None
    took = sorted(seconds)
    return round(statistics.median(took), 2), round(took[-(-95 * len(took) // 100) - 1], 2)


def judge(exam: dict[str, Any], router: dict[str, Any] | None) -> dict[str, Any]:  # noqa: PLR0915
    """The three gates, each with what it was judged on, and the whole."""
    void = void_because(exam, router)
    verdict: dict[str, Any] = {
        "_generated_by": "python scripts/judge-three-gates.py",
        "rules": RULES,
        "bank": exam.get("bank"),
        "seed": exam.get("seed"),
        "void_because": void,
        "verdict": "VOID",
    }
    if void:
        # Nothing is computed over a run that decides nothing: its figures would be read.
        return verdict

    rows = exam["rows"]
    by, given = _right(rows)
    cells = sorted({row["arm"] for row in rows} - {TISSUE})
    kinds = sorted({row["kind"] for row in rows if row["arm"] == TISSUE})
    spent: dict[str, int] = {}
    seconds: dict[str, list[float]] = {}
    for row in rows:
        if row["arm"] == TISSUE:
            spent[row["kind"]] = spent.get(row["kind"], 0) + row["generations"]
            seconds.setdefault(row["kind"], []).append(row["seconds"])
    routed, _ = _right(router["rows"]) if router else ({}, 0)

    def right(arm: str, kind: str) -> int:
        return sum(by[arm, kind].values())

    counted = [kind for kind in kinds if len(by[TISSUE, kind]) >= TASKS_THAT_COUNT]
    too_few = [kind for kind in kinds if kind not in counted]
    one_cell = [kind for kind in counted if kind not in TWO_CELL_KINDS]

    # Gate 1 · the sum: where one cell suffices, the tissue is at the height of the best.
    sum_kinds = {}
    for kind in one_cell:
        best = max(cells, key=lambda cell: right(cell, kind))
        sum_kinds[kind] = {
            "tasks": len(by[TISSUE, kind]),
            "tissue_right": right(TISSUE, kind),
            "best_cell": best,
            "best_cell_right": right(best, kind),
            "passes": right(TISSUE, kind) >= right(best, kind),
        }
    tasks_all = sum(len(by[TISSUE, kind]) for kind in one_cell)

    def share_by_kind(arm: str) -> float:
        shares = [right(arm, kind) / len(by[TISSUE, kind]) for kind in one_cell]
        return sum(shares) / len(shares) if shares else 0.0

    tissue_all = sum(right(TISSUE, kind) for kind in one_cell)
    best_all = max(sum(right(cell, kind) for kind in one_cell) for cell in cells)
    best_share = max(share_by_kind(cell) for cell in cells)
    margin = hundredths(ABOVE_THE_BEST_CELL, tasks_all)
    overall = {
        "tasks": tasks_all,
        "tissue_right": tissue_all,
        "best_single_cell_right": best_all,
        "must_be_at_least": best_all + margin,
        "tissue_share_kinds_alike": round(share_by_kind(TISSUE), 4),
        "best_single_cell_share_kinds_alike": round(best_share, 4),
        "passes": bool(one_cell)
        and tissue_all >= best_all + margin
        and share_by_kind(TISSUE) > best_share,
    }
    gate_sum = {
        "kinds": sum_kinds,
        "overall": overall,
        "passes": overall["passes"] and all(kind["passes"] for kind in sum_kinds.values()),
    }

    # Gate 2 · the interstice: what no cell can do, above every cell and above a router.
    between = {}
    for kind in TWO_CELL_KINDS:
        ours = by.get((TISSUE, kind), {})
        if len(ours) < TASKS_THAT_COUNT:
            between[kind] = {"tasks": len(ours), "passes": False, "why": "too few tasks to decide"}
            continue
        against = {cell: above(*_pairs(ours, by[cell, kind])) for cell in cells}
        nearest = max(against, key=lambda cell: against[cell])
        theirs = routed[TISSUE, kind]
        router_right = sum(theirs.values())
        over_the_router = above(*_pairs(ours, theirs))
        needed = max(ABOVE_THE_ROUTER_AT_LEAST, hundredths(ABOVE_THE_ROUTER, len(ours)))
        at_least = hundredths(TWO_CELL_SHARE, len(ours))
        checks = {
            "share": right(TISSUE, kind) >= at_least,
            "above_every_cell": all(p <= LEVEL for p in against.values()),
            "above_the_router_by_count": right(TISSUE, kind) - router_right >= needed,
            "above_the_router_by_the_test": over_the_router <= LEVEL,
        }
        between[kind] = {
            "tasks": len(ours),
            "tissue_right": right(TISSUE, kind),
            "must_be_at_least": at_least,
            "nearest_cell": nearest,
            "p_above_the_nearest_cell": round(against[nearest], 6),
            "router_right": router_right,
            "must_be_above_the_router_by": needed,
            "p_above_the_router": round(over_the_router, 6),
            "checks": checks,
            "passes": all(checks.values()),
        }
    gate_between = {"kinds": between, "passes": all(k["passes"] for k in between.values())}

    # Gate 3 · resources: one generation where one cell suffices, and more right answers for
    # each generation paid than the best single cell, which pays one a task.
    cost = {}
    for kind in counted:
        tasks = len(by[TISSUE, kind])
        most = GENERATIONS_TWO_CELLS if kind in TWO_CELL_KINDS else GENERATIONS_ONE_CELL
        median, p95 = _took(seconds.get(kind, []))
        cost[kind] = {
            "generations_a_task": round(spent[kind] / tasks, 3),
            "at_most": most,
            "seconds_median": median,
            "seconds_p95": p95,
            "passes": spent[kind] <= most * tasks,
        }
    tasks_every = sum(len(by[TISSUE, kind]) for kind in counted)
    paid = sum(spent[kind] for kind in counted)
    tissue_every = sum(right(TISSUE, kind) for kind in counted)
    cell_every = max(sum(right(cell, kind) for kind in counted) for cell in cells)

    def per_generation_by_kind(arm: str) -> float:
        shares = [
            right(arm, kind) / (spent[kind] if arm == TISSUE else len(by[TISSUE, kind]))
            for kind in counted
        ]
        return sum(shares) / len(shares) if shares else 0.0

    best_by_kind = max(per_generation_by_kind(cell) for cell in cells)
    for_what_it_pays = {
        "tissue_right": tissue_every,
        "tissue_generations": paid,
        "best_single_cell_right": cell_every,
        "its_generations": tasks_every,
        "tissue_right_a_generation": round(tissue_every / paid, 4) if paid else None,
        "best_single_cell_right_a_generation": round(cell_every / tasks_every, 4)
        if tasks_every
        else None,
        "tissue_kinds_alike": round(per_generation_by_kind(TISSUE), 4),
        "best_single_cell_kinds_alike": round(best_by_kind, 4),
        "pooled_passes": bool(counted) and tissue_every * tasks_every > cell_every * paid,
        "kinds_alike_passes": bool(counted) and per_generation_by_kind(TISSUE) > best_by_kind,
    }
    for_what_it_pays["passes"] = (
        for_what_it_pays["pooled_passes"] and for_what_it_pays["kinds_alike_passes"]
    )
    gate_resources = {
        "kinds": cost,
        "right_answers_for_what_is_paid": for_what_it_pays,
        "passes": for_what_it_pays["passes"] and all(kind["passes"] for kind in cost.values()),
    }

    gates = {"sum": gate_sum, "interstice": gate_between, "resources": gate_resources}
    passed = all(gate["passes"] for gate in gates.values())
    return verdict | {
        "kinds_counted": counted,
        "kinds_with_too_few_tasks": too_few,
        "cell_requests_that_failed_and_were_given_as_right": given,
        # Not a refusal and not one answer: whoever reads the verdict has to know whether
        # the cell cannot do the kind or was down, which these rows do not say.
        "kinds_a_cell_failed_whole_without_refusing": sorted(
            {
                f"{row['arm']} / {row['kind']}"
                for row in rows
                if row["arm"] != TISSUE
                and row["status"] not in (OK, CANNOT)
                and not any(
                    other["status"] == OK
                    for other in rows
                    if (other["arm"], other["kind"]) == (row["arm"], row["kind"])
                )
            }
        ),
        "gates": gates,
        "verdict": "PASSED" if passed else "FAILED",
    }


def _rows(
    kind: str, arm: str, right: int | set[int], of: int, generations: int | None = None
) -> list[dict[str, Any]]:
    """Rows written by hand: the first `right` tasks right, or the tasks of those numbers."""
    which = set(range(right)) if isinstance(right, int) else right
    rows = []
    for index in range(of):
        row: dict[str, Any] = {
            "kind": kind,
            "task": f"{kind}-{index}",
            "arm": arm,
            "right": index in which,
            "status": OK,
            "seconds": 1.0,
        }
        if generations is not None:
            row["generations"] = generations
        rows.append(row)
    return rows


def _exam(
    tissue: dict[str, tuple[Any, int, int]] | None = None,
    cells: dict[str, dict[str, Any]] | None = None,
    router: Any = 10,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """A tissue that passes, unless told otherwise: (right, tasks, generations) by kind."""
    told: dict[str, tuple[Any, int, int]] = {
        "text": (40, 40, 1),
        "mask": (40, 40, 1),
        "joint": (36, 40, 2),
        "joint-fact": (34, 40, 2),
        "small": (0, 5, 4),
    }
    told.update(tissue or {})
    # One cell has the text and no mask, the other the mask and no text; none the joint.
    alone: dict[str, dict[str, Any]] = {
        "words": {"text": 40, "small": 5},
        "shapes": {"mask": 40},
    }
    alone.update(cells or {})
    rows, off = [], []
    for kind, (right, of, generations) in told.items():
        rows += _rows(kind, TISSUE, right, of, generations)
        for cell, has in alone.items():
            rows += _rows(kind, cell, has.get(kind, 0), of)
        routed = router if kind in TWO_CELL_KINDS else right
        off += _rows(kind, TISSUE, routed, of, 1)
    return {"bank": "b", "seed": 1, "rows": rows}, {"bank": "b", "seed": 1, "rows": off}


def self_test() -> int:  # noqa: PLR0915
    """The rules on rows written by hand: a tissue that passes, and one fault at a time.

    Each rule is taken at its edge: the last count that passes and the first that does not.
    """

    def verdict(**changed: Any) -> dict[str, Any]:
        return judge(*_exam(**changed))

    good = verdict()
    assert good["verdict"] == "PASSED", good
    assert good["kinds_with_too_few_tasks"] == ["small"], good
    assert all(gate["passes"] for gate in good["gates"].values()), good

    # Rule 1 · thirty tasks count and twenty-nine do not.
    assert "text" in verdict(tissue={"text": (30, 30, 1)})["kinds_counted"]
    few = verdict(tissue={"text": (29, 29, 1)})
    assert few["kinds_with_too_few_tasks"] == ["small", "text"], few
    edge = verdict(tissue={"joint": (27, 30, 2)}, router=10)
    assert edge["gates"]["interstice"]["kinds"]["joint"]["passes"], edge
    short = verdict(tissue={"joint": (29, 29, 2)})
    assert short["gates"]["interstice"]["kinds"]["joint"]["why"] == "too few tasks to decide"
    assert short["verdict"] == "FAILED"

    # Rule 2 · one task under the best cell of a kind fails the sum, whatever the rest.
    under = verdict(tissue={"text": (39, 40, 1)})
    assert under["verdict"] == "FAILED", under
    assert not under["gates"]["sum"]["kinds"]["text"]["passes"]
    assert under["gates"]["sum"]["kinds"]["mask"]["passes"]
    assert under["gates"]["interstice"]["passes"]

    # Rule 3 · over all kinds, two hundredths above the best single cell: 80 against 78 is
    # the last that passes (two of eighty tasks), 80 against 79 is not.
    both = {"words": {"text": 40, "mask": 38, "small": 5}}
    assert verdict(cells=both)["gates"]["sum"]["overall"]["passes"]
    both = {"words": {"text": 40, "mask": 39, "small": 5}}
    near = verdict(cells=both)
    assert not near["gates"]["sum"]["overall"]["passes"], near
    assert all(kind["passes"] for kind in near["gates"]["sum"]["kinds"].values())
    assert near["verdict"] == "FAILED"
    # ... and the mean of the kinds strictly above: equal means do not pass, though the
    # count is six above where three were needed.
    level = verdict(
        tissue={"text": (36, 40, 1), "mask": (100, 100, 1)},
        cells={"words": {"text": 40, "mask": 90, "small": 5}},
    )["gates"]["sum"]["overall"]
    assert level["tissue_right"] >= level["must_be_at_least"], level
    assert level["tissue_share_kinds_alike"] == level["best_single_cell_share_kinds_alike"]
    assert not level["passes"], level

    # Rule 4 · eight tenths of a two-cell kind: 32 of 40 passes and 31 does not; the other
    # kind does not save it.
    assert verdict(tissue={"joint-fact": (32, 40, 2)})["verdict"] == "PASSED"
    low = verdict(tissue={"joint-fact": (31, 40, 2)})
    assert low["verdict"] == "FAILED"
    assert not low["gates"]["interstice"]["kinds"]["joint-fact"]["checks"]["share"]
    assert low["gates"]["interstice"]["kinds"]["joint"]["passes"]
    # ... above EVERY cell: one cell near the tissue is enough to fail, the other at none.
    close = verdict(cells={"shapes": {"mask": 40, "joint": 33}})
    checks = close["gates"]["interstice"]["kinds"]["joint"]["checks"]
    assert not checks["above_every_cell"], close
    assert checks["share"]
    assert checks["above_the_router_by_count"]
    assert close["gates"]["interstice"]["kinds"]["joint"]["nearest_cell"] == "shapes"
    # ... above the router by five tasks or a tenth: 36 against 31 passes the count (and the
    # test, five of five), 36 against 32 does not.
    by_five = verdict(router=31)["gates"]["interstice"]["kinds"]["joint"]["checks"]
    assert by_five["above_the_router_by_count"]
    assert by_five["above_the_router_by_the_test"]
    by_four = verdict(router=32)["gates"]["interstice"]["kinds"]["joint"]["checks"]
    assert not by_four["above_the_router_by_count"]
    # ... and by the test alone: five above in the count, 12 tasks against 7 is not shown.
    crossed = set(range(24)) | set(range(36, 40)) | {24, 25, 26}
    mixed = verdict(router=crossed)
    checks = mixed["gates"]["interstice"]["kinds"]["joint"]["checks"]
    assert checks["above_the_router_by_count"], mixed
    assert not checks["above_the_router_by_the_test"], mixed
    assert mixed["verdict"] == "FAILED"

    # Rule 5 · generations where one cell suffices: 48 for 40 tasks is 1.2 and passes, 49 not.
    def spending(kind: str, total: int, right: int = 40) -> dict[str, Any]:
        exam, off = _exam()
        mine = [row for row in exam["rows"] if row["arm"] == TISSUE and row["kind"] == kind]
        for index, row in enumerate(mine):
            row["generations"] = total // 40 + (index < total % 40)
            row["right"] = index < right
        return judge(exam, off)

    assert spending("text", 48)["gates"]["resources"]["kinds"]["text"]["passes"]
    dear = spending("text", 49)
    assert not dear["gates"]["resources"]["kinds"]["text"]["passes"]
    assert dear["gates"]["sum"]["passes"]
    assert dear["verdict"] == "FAILED"
    # ... and where two are needed: 100 for 40 tasks is 2.5 and passes, 101 does not.
    assert spending("joint", 100, 36)["gates"]["resources"]["kinds"]["joint"]["passes"]
    assert not spending("joint", 101, 36)["gates"]["resources"]["kinds"]["joint"]["passes"]
    # ... and more right for each generation than the best single cell, strictly: 150 right
    # for 320 generations against 75 for 160 is the same, and does not pass.
    same = verdict(
        tissue={"joint": (36, 40, 3), "joint-fact": (34, 40, 3)},
        cells={"words": {"text": 40, "mask": 35, "small": 5}},
    )["gates"]["resources"]["right_answers_for_what_is_paid"]
    assert same["tissue_right"] * same["its_generations"] == (
        same["best_single_cell_right"] * same["tissue_generations"]
    ), same
    assert not same["pooled_passes"], same
    assert same["kinds_alike_passes"], same
    assert not same["passes"], same
    # ... and by kinds alike: a cell with every one-cell kind is at one right a generation
    # on half of the kinds, the tissue at less on the two-cell kinds it pays twice for.
    alike = verdict(cells={"words": {"text": 40, "mask": 40, "small": 5}})
    paid = alike["gates"]["resources"]["right_answers_for_what_is_paid"]
    assert paid["pooled_passes"], paid
    assert paid["kinds_alike_passes"], paid
    thin = verdict(
        tissue={"joint": (32, 40, 2), "joint-fact": (32, 40, 2), "text": (40, 40, 1)},
        cells={"words": {"text": 40, "mask": 40, "joint": 16, "joint-fact": 16, "small": 5}},
    )["gates"]["resources"]["right_answers_for_what_is_paid"]
    assert thin["tissue_kinds_alike"] == thin["best_single_cell_kinds_alike"], thin
    assert not thin["kinds_alike_passes"], thin

    # Rule 6 · what voids a run. Each is one fault in a run that passes.
    def void(spoil: Any, *, no_router: bool = False) -> bool:
        exam, off = _exam()
        spoil(exam, off)
        judged = judge(exam, None if no_router else off)
        return judged["verdict"] == "VOID" and "gates" not in judged

    def tissue_row(exam: dict[str, Any], kind: str = "text") -> dict[str, Any]:
        return next(r for r in exam["rows"] if r["arm"] == TISSUE and r["kind"] == kind)

    def cell_row(exam: dict[str, Any], cell: str, kind: str, *, right: bool) -> dict[str, Any]:
        return next(
            r for r in exam["rows"] if (r["arm"], r["kind"], r["right"]) == (cell, kind, right)
        )

    assert not void(lambda exam, off: None)
    assert void(lambda exam, off: None, no_router=True)
    assert void(lambda exam, off: tissue_row(exam).update(status=502))
    # A request that failed is wrong and nothing else: it is the failure that voids.
    assert void(lambda exam, off: tissue_row(exam, "small").update(status=502))
    assert void(lambda exam, off: off["rows"][-1].update(status=502))
    assert void(lambda exam, off: tissue_row(exam).pop("generations"))
    for cost in (0, -1, True, 1.5, float("nan"), "1"):
        assert void(lambda exam, off, cost=cost: tissue_row(exam).update(generations=cost)), cost
    assert void(lambda exam, off: tissue_row(exam).update(right="false"))
    assert void(lambda exam, off: tissue_row(exam).pop("seconds"))
    for took in (-1.0, float("inf"), True, "1"):
        assert void(lambda exam, off, took=took: tissue_row(exam).update(seconds=took)), took
    assert void(lambda exam, off: off["rows"][0].pop("seconds"))
    assert void(lambda exam, off: cell_row(exam, "shapes", "mask", right=True).pop("status"))
    assert void(lambda exam, off: cell_row(exam, "shapes", "mask", right=True).update(status=True))
    assert void(
        lambda exam, off: cell_row(exam, "shapes", "mask", right=True).update(status=CANNOT)
    )
    assert void(lambda exam, off: off["rows"][0].pop("status"))
    assert void(lambda exam, off: off["rows"].extend(_rows("text", "words", 40, 40)))
    assert void(lambda exam, off: exam["rows"].append(dict(tissue_row(exam))))
    assert void(lambda exam, off: exam["rows"].remove(cell_row(exam, "words", "text", right=True)))
    assert void(lambda exam, off: exam["rows"].extend(_rows("more", "words", 30, 30)))
    assert void(lambda exam, off: exam.update(rows=[r for r in exam["rows"] if r["arm"] == TISSUE]))
    for kind in TWO_CELL_KINDS:

        def without(exam: dict[str, Any], off: dict[str, Any], kind: str = kind) -> None:
            for file in (exam, off):
                file["rows"] = [row for row in file["rows"] if row["kind"] != kind]

        assert void(without), kind
    assert void(lambda exam, off: off.update(bank="another"))
    assert void(lambda exam, off: off.update(seed=2))
    assert void(lambda exam, off: exam.pop("seed") and off.pop("seed"))
    assert void(lambda exam, off: off["rows"].pop())
    assert void(lambda exam, off: off["rows"][0].update(status=502))
    assert void(lambda exam, off: off["rows"][0].update(generations=0))
    assert void(lambda exam, off: off["rows"].append(dict(off["rows"][0])))

    # A cell that answers a kind and fails one request in it is given that task: the sum
    # then asks of the tissue what the cell might have had.
    exam, off = _exam(cells={"words": {"text": 39, "small": 5}}, tissue={"text": (39, 40, 1)})
    assert judge(exam, off)["gates"]["sum"]["kinds"]["text"]["passes"]
    cell_row(exam, "words", "text", right=False).update(status=502)
    lost = judge(exam, off)
    assert lost["cell_requests_that_failed_and_were_given_as_right"] == 1, lost
    assert lost["gates"]["sum"]["kinds"]["text"]["best_cell_right"] == 40
    assert not lost["gates"]["sum"]["kinds"]["text"]["passes"]
    # A cell that says it cannot do a task, or answers none of a kind, has it wrong.
    exam, off = _exam()
    for row in exam["rows"]:
        if (row["arm"], row["kind"]) == ("shapes", "text"):
            row["status"] = 502
    cell_row(exam, "words", "mask", right=False).update(status=CANNOT)
    cannot = judge(exam, off)
    assert cannot["verdict"] == "PASSED", cannot
    assert cannot["cell_requests_that_failed_and_were_given_as_right"] == 0
    assert cannot["kinds_a_cell_failed_whole_without_refusing"] == ["shapes / text"]

    # The arithmetic: whole numbers, the nearest rank, and the test itself.
    assert hundredths(ABOVE_THE_BEST_CELL, 150) == 3
    assert hundredths(ABOVE_THE_ROUTER, 70) == 7
    assert hundredths(TWO_CELL_SHARE, 114) == 92
    assert (hundredths(2, 151), hundredths(80, 36)) == (4, 29)
    assert _took([float(n) for n in range(1, 21)]) == (10.5, 19.0)
    assert _took([]) == (None, None)
    assert above(8, 0) < above(5, 0) <= LEVEL < above(4, 0) < above(5, 3)
    assert above(0, 0) == 1.0
    print("self-test: ok")
    return 0


def main() -> int:
    """Read the files, judge, print and optionally write the verdict."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--exam", help="the run of measure-coverage.py to judge")
    parser.add_argument("--router", help="the same bank asked with the hand-on switched off")
    parser.add_argument("--out", help="where to write the verdict as JSON")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.exam:
        parser.error("--exam is required")
    exam = json.loads(Path(args.exam).read_text(encoding="utf-8"))
    router = json.loads(Path(args.router).read_text(encoding="utf-8")) if args.router else None
    verdict = judge(exam, router)
    text = json.dumps(verdict, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if verdict["verdict"] == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
