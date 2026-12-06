"""Judges an exam of the tissue asked three times: the gates are read on the three together.

Two askings of one bank by one binary differ from each other by as much as the tissue was
under its best cell (report, 23.143), and what moves from one asking to the next is the
teaching (23.146). So the exam after it is three askings: three teachings from nothing, each
asked the whole bank once, with its router. This script reads the six files and says PASSED,
FAILED or VOID. It asks nothing of any node and changes nothing.

How three askings count was decided before any of them was asked (report, 23.147 and
23.148), by three voices each apart:

- **the three gates are read on the three askings together**, by `scripts/judge-three-gates.py`
  as it stands, loaded from beside this file and not touched (its digest is written into the
  verdict): every task stands three times, named by its asking, so that kind by kind the
  tissue's right answers over the three are held against the best cell's over the three, the
  counts of the interstice are summed, and generations a task are the mean over the tasks of
  the three;
- **a floor**: in no asking, in no kind, counted by the judge or not, is the tissue under
  the best cell of that asking by more than `FLOOR_TASKS` tasks;
- the table of each asking, as that judge reads it alone, is printed beside and decides
  nothing by itself.

Two things are read so that three askings are never an easier exam than one:

- what a cell's failed request is, is settled asking by asking, as the judge settles it,
  before the three are joined: a cell that answered none of a kind in one asking cannot do
  it in that asking, whatever it answered in another. What that settling would hide in the
  three read together (a cell that failed a kind whole without refusing, the requests given
  as right) is carried to the verdict from each asking;
- where the judge asks for a count of tasks rounded up (the share of a two-cell kind, how
  far above the router, how far above the best single cell), the count asked of the three
  together is the sum of what the judge asks of each asking, never the smaller figure that
  rounding once over the three would give. A two-cell kind too small for the judge to say
  what one asking needs keeps the judge's own count over the three.

The three read together are read whole (two auditors, against the author's first draft): a
kind of twenty tasks an asking is sixty tasks over the three, and counts.

VOID, and nothing is said of the gates: a file that is not an object of rows; any asking
void by the judge (a void asking is not mended by the other two); the askings not of one
bank, one seed, one set of arms and one set of tasks; two of the exams, or two of the
routers, being the same rows, times and all (one run handed in twice: two real askings may
agree on every answer, and never on every time).

`--empty-is-wrong` is the rule of `scripts/judge-asked-twice.py`, loaded from beside this
file too: a request a node says ended with its model having spent its room and written no
answer is read as answered, and wrong.

    python scripts/judge-asked-thrice.py --exam 1.json 2.json 3.json \
        --router 1-off.json 2-off.json 3-off.json [--empty-is-wrong]
    python scripts/judge-asked-thrice.py --self-test
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import itertools
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
JUDGE_FILE = "judge-three-gates.py"
TWICE_FILE = "judge-asked-twice.py"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    assert spec is not None, file
    assert spec.loader is not None, file
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


JUDGE = _load("judge_three_gates", JUDGE_FILE)
TWICE = _load("judge_asked_twice", TWICE_FILE)
OK = JUDGE.OK
TISSUE = JUDGE.TISSUE

ASKINGS = ("first", "second", "third")
#: The floor: in one asking, in one kind, the tissue may be under the best cell of that
#: asking by so many tasks and no more (decided by three apart, two of three; 23.148).
FLOOR_TASKS = 3


def settled(run: dict[str, Any]) -> dict[str, Any]:
    """One asking with every cell's failed request settled as the judge settles it.

    A request a cell failed in a kind where it answered something becomes an answer, right;
    one in a kind where it answered nothing becomes an answer, wrong. Read by the judge the
    asking says what it said before, and joined to others it no longer lends them its doubt.
    """
    by, _ = JUDGE._right(run["rows"])  # noqa: SLF001
    rows = [
        row
        if row["arm"] == TISSUE
        else row | {"status": OK, "right": by[row["arm"], row["kind"]][row["task"]]}
        for row in run["rows"]
    ]
    return run | {"rows": rows}


def together(askings: list[dict[str, Any]]) -> dict[str, Any]:
    """The askings as one file: every task three times, named by its asking."""
    rows = [
        row | {"task": f"{row['task']} ({which} asking)"}
        for which, run in zip(ASKINGS, askings, strict=True)
        for row in run["rows"]
    ]
    return {"bank": askings[0].get("bank"), "seed": askings[0].get("seed"), "rows": rows}


def void_because(askings: list[Any], what: str) -> list[str]:
    """Why three files are not one thing asked three times, if they are not."""
    if not all(
        isinstance(run, dict) and JUDGE._well_formed(run.get("rows"))  # noqa: SLF001
        for run in askings
    ):
        return [f"a file of {what} is not rows of arm, kind, task, status and right or wrong"]
    why: list[str] = []
    named = list(zip(ASKINGS, askings, strict=True))
    for (one, first), (other, second) in itertools.combinations(named, 2):
        # The pair as the judge of two askings reads it, said with the names of these two.
        why.extend(
            reason.replace("the two askings", f"the {one} and the {other} asking")
            for reason in TWICE.void_because([first, second], what)
        )
    return why


def under_the_floor(exams: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every asking and kind in which the tissue is under the best cell by more than the floor.

    Every kind the tissue was asked, counted by the judge or too small to count: the floor
    is of tasks, and a kind of five can be four under.
    """
    under = []
    for which, exam in zip(ASKINGS, exams, strict=True):
        by, _ = JUDGE._right(exam["rows"])  # noqa: SLF001
        cells = sorted({arm for arm, _ in by} - {TISSUE})
        for kind in sorted({kind for arm, kind in by if arm == TISSUE}):
            ours = sum(by[TISSUE, kind].values())
            best = max(sum(by[cell, kind].values()) for cell in cells)
            if ours < best - FLOOR_TASKS:
                under.append(
                    {"asking": which, "kind": kind, "tissue_right": ours, "best_cell_right": best}
                )
    return under


def summed_counts(whole: dict[str, Any], each: list[dict[str, Any]]) -> dict[str, Any]:
    """The counts the judge rounds up, asked of the three as the sum of what each asking needs."""
    checks: dict[str, Any] = {}
    overall = whole["gates"]["sum"]["overall"]
    margin = sum(
        alone["gates"]["sum"]["overall"]["must_be_at_least"]
        - alone["gates"]["sum"]["overall"]["best_single_cell_right"]
        for alone in each
    )
    checks["above_the_best_single_cell"] = {
        "tissue_right": overall["tissue_right"],
        "must_be_at_least": overall["best_single_cell_right"] + margin,
        "passes": overall["tissue_right"] >= overall["best_single_cell_right"] + margin,
    }
    for kind, joined in whole["gates"]["interstice"]["kinds"].items():
        alone = [one["gates"]["interstice"]["kinds"][kind] for one in each]
        if "tissue_right" not in joined:
            # Too few tasks over the three to decide: the judge has already failed the kind.
            checks[kind] = {"passes": False, "why": "too few tasks to decide"}
            continue
        if not all("must_be_at_least" in one for one in alone):
            # Too few tasks for the judge to say what one asking needs: nothing to sum, and
            # the judge's own count over the three, already read, is the one that stands.
            checks[kind] = {
                "passes": True,
                "why": "too few tasks in an asking to sum: the judge's count over the three",
            }
            continue
        share = sum(one["must_be_at_least"] for one in alone)
        over = sum(one["must_be_above_the_router_by"] for one in alone)
        checks[kind] = {
            "tissue_right": joined["tissue_right"],
            "must_be_at_least": share,
            "router_right": joined["router_right"],
            "must_be_above_the_router_by": over,
            "passes": joined["tissue_right"] >= share
            and joined["tissue_right"] - joined["router_right"] >= over,
        }
    return {"checks": checks, "passes": all(check["passes"] for check in checks.values())}


def differs_from_itself(askings: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, int]]]:
    """By arm and kind: tasks answered the three times, and those not the same in the three."""
    tables = [
        {(row["arm"], row["kind"], row["task"]): row for row in run["rows"]} for run in askings
    ]
    out: dict[str, dict[str, dict[str, int]]] = {}
    for key in sorted(tables[0]):
        rows = [table.get(key) for table in tables]
        if any(row is None or row["status"] != OK for row in rows):
            continue
        arm, kind, _ = key
        count = out.setdefault(arm, {}).setdefault(
            kind, {"answered_the_three_times": 0, "not_the_same_the_three_times": 0}
        )
        count["answered_the_three_times"] += 1
        count["not_the_same_the_three_times"] += len({row["right"] for row in rows if row}) > 1
    return out


def judge_thrice(
    exams: list[dict[str, Any]], routers: list[dict[str, Any]], *, empty_is_wrong: bool = False
) -> dict[str, Any]:
    """The three gates on the three askings together, and the floor in each."""
    verdict: dict[str, Any] = {
        "_generated_by": "python scripts/judge-asked-thrice.py"
        + (" --empty-is-wrong" if empty_is_wrong else ""),
        "judged_by": JUDGE_FILE,
        "judge_sha256": hashlib.sha256((HERE / JUDGE_FILE).read_bytes()).hexdigest(),
        "rules": JUDGE.RULES,
        "asked": len(ASKINGS),
        "how_three_askings_count": "the gates on the three together; a floor in each asking",
        "floor_tasks": FLOOR_TASKS,
        "a_cell_that_wrote_nothing": "answered, and wrong"
        if empty_is_wrong
        else "a failed request, as the judge reads it",
        "bank": None,
        "seed": None,
        "void_because": [],
        "verdict": "VOID",
    }
    if len(exams) != len(ASKINGS) or len(routers) != len(ASKINGS):
        return verdict | {"void_because": ["the exam is three askings and three routers"]}
    void = void_because(exams, "the exam") + void_because(routers, "the router")
    if isinstance(exams[0], dict):
        verdict |= {"bank": exams[0].get("bank"), "seed": exams[0].get("seed")}
    if void:
        return verdict | {"void_because": void}
    read = [0] * len(ASKINGS)
    if empty_is_wrong:
        # Into a list of its own: what the caller handed in is left as it was.
        exams, read = map(list, zip(*map(TWICE.an_answer_of_nothing, exams), strict=True))
        # One asking handed in twice, once as written and once already read so.
        void = void_because(exams, "the exam")
        if void:
            return verdict | {"void_because": void}
    each = [JUDGE.judge(exam, router) for exam, router in zip(exams, routers, strict=True)]
    for which, alone in zip(ASKINGS, each, strict=True):
        void.extend(f"the {which} asking: {why}" for why in alone["void_because"])
    if void:
        return verdict | {"void_because": void}
    whole = JUDGE.judge(together([settled(exam) for exam in exams]), together(routers))
    if whole["void_because"]:
        return verdict | {
            "void_because": [f"the three askings together: {why}" for why in whole["void_because"]]
        }
    floor = under_the_floor(exams)
    counts = summed_counts(whole, each)
    passed = whole["verdict"] == "PASSED" and counts["passes"] and not floor
    given = "cell_requests_that_failed_and_were_given_as_right"
    failed_whole = "kinds_a_cell_failed_whole_without_refusing"
    return verdict | {
        "verdict": "PASSED" if passed else "FAILED",
        "gates": {name: gate["passes"] for name, gate in whole["gates"].items()},
        "counts_summed_asking_by_asking": counts,
        "under_the_floor": floor,
        # Settled before the three were joined, so the three together no longer say it.
        given: {which: alone[given] for which, alone in zip(ASKINGS, each, strict=True)},
        failed_whole: {
            which: alone[failed_whole] for which, alone in zip(ASKINGS, each, strict=True)
        },
        "requests_read_as_an_answer_of_nothing": dict(zip(ASKINGS, read, strict=True)),
        "an_arm_differs_from_itself_and_it_decides_nothing": differs_from_itself(exams),
        "the_three_askings_together": whole,
        "each_asking_and_it_decides_nothing_by_itself": dict(zip(ASKINGS, each, strict=True)),
    }


def self_test() -> int:  # noqa: PLR0915
    """Three askings written by hand: the sum over the three, the floor, and every void."""
    exam = JUDGE._exam  # noqa: SLF001

    def asking(number: int, **changed: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        """One asking: the same tasks, and never the same times as another.

        The small kind of the judge's own hand-made exam has the tissue five under its cell,
        which decides nothing there and is under the floor here: the tissue is given it.
        """
        changed["tissue"] = {"small": (5, 5, 4)} | changed.get("tissue", {})
        run, off = exam(**changed)
        for row in run["rows"] + off["rows"]:
            row["seconds"] = 1.0 + number / 2
        return run, off

    def thrice(*changes: dict[str, Any], **how: Any) -> dict[str, Any]:
        runs = [asking(number, **change) for number, change in enumerate(changes)]
        return judge_thrice([run for run, _ in runs], [off for _, off in runs], **how)

    def is_void(told: dict[str, Any], saying: str) -> None:
        assert told["verdict"] == "VOID", told
        assert any(saying in why for why in told["void_because"]), told
        assert "the_three_askings_together" not in told, told

    good = thrice({}, {}, {})
    assert good["verdict"] == "PASSED", good
    assert good["asked"] == 3, good
    assert good["floor_tasks"] == 3, good
    untouched = hashlib.sha256((HERE / JUDGE_FILE).read_bytes()).hexdigest()
    assert good["judge_sha256"] == untouched, "the digest is of the judge that was loaded"
    assert good["rules"] is JUDGE.RULES, good
    whole = good["the_three_askings_together"]
    assert whole["gates"]["sum"]["kinds"]["text"]["tasks"] == 120, whole
    assert [
        a["verdict"] for a in good["each_asking_and_it_decides_nothing_by_itself"].values()
    ] == ["PASSED"] * 3
    # The three are read whole. `small` has five tasks an asking, fifteen over the three,
    # and still decides nothing; a kind of twelve is thirty-six over the three and counts:
    # two under its cell in each asking is over the floor and six under over the three.
    assert whole["kinds_with_too_few_tasks"] == ["small"], whole
    twelve = {"tissue": {"small": (10, 12, 1)}, "cells": {"words": {"text": 40, "small": 12}}}
    grown = thrice(twelve, twelve, twelve)
    assert "small" in grown["the_three_askings_together"]["kinds_counted"], grown
    assert grown["under_the_floor"] == [], grown
    assert grown["gates"] == {"sum": False, "interstice": True, "resources": True}, grown
    assert grown["verdict"] == "FAILED", "three times twelve tasks is a kind that counts"
    # A two-cell kind of twenty tasks an asking is sixty over the three and is judged, where
    # each asking alone says it is too few to decide; nothing of an asking is there to sum.
    twenty = {"tissue": {"joint": (18, 20, 2)}}
    sixty = thrice(twenty, twenty, twenty)
    assert sixty["verdict"] == "PASSED", sixty
    assert {
        alone["verdict"] for alone in sixty["each_asking_and_it_decides_nothing_by_itself"].values()
    } == {"FAILED"}, sixty
    assert "why" in sixty["counts_summed_asking_by_asking"]["checks"]["joint"], sixty
    assert "why" not in sixty["counts_summed_asking_by_asking"]["checks"]["joint-fact"], sixty
    lost_joint = {"tissue": {"joint": (15, 20, 2)}}
    assert thrice(lost_joint, lost_joint, lost_joint)["verdict"] == "FAILED", "45 of 60 is not 48"

    # One task under the best cell over the three fails, in whichever asking it was lost.
    under: dict[str, Any] = {"tissue": {"text": (39, 40, 1)}}
    for lost_in in range(3):
        failed = thrice(*[under if number == lost_in else {} for number in range(3)])
        assert failed["verdict"] == "FAILED", failed
        assert failed["gates"] == {"sum": False, "interstice": True, "resources": True}, failed
        assert failed["under_the_floor"] == [], failed
    # A task lost by the tissue in one asking and by its best cell in another: level over the
    # three, and passed, where each asking judged by itself would have failed the first.
    cell_under = {"cells": {"words": {"text": 39, "small": 5}}}
    level = thrice(under, cell_under, {})
    assert level["verdict"] == "PASSED", level
    alone = level["each_asking_and_it_decides_nothing_by_itself"]
    assert alone["first"]["verdict"] == "FAILED", alone["first"]
    differs = level["an_arm_differs_from_itself_and_it_decides_nothing"]
    assert differs[TISSUE]["text"] == {
        "answered_the_three_times": 40,
        "not_the_same_the_three_times": 1,
    }, differs
    assert differs["shapes"]["mask"]["not_the_same_the_three_times"] == 0

    # The floor. The tissue four under its best cell in one asking, and the cell four under
    # the tissue in each of the other two: over the three the tissue is above, and the exam
    # fails by the floor alone. Three under is not under the floor.
    def lost(tasks: int) -> dict[str, Any]:
        return {"tissue": {"text": (40 - tasks, 40, 1)}}

    made_up = {"cells": {"words": {"text": 36, "small": 5}}}
    floored = thrice(lost(4), made_up, made_up)
    assert floored["the_three_askings_together"]["verdict"] == "PASSED", floored
    assert floored["verdict"] == "FAILED", floored
    assert floored["under_the_floor"] == [
        {"asking": "first", "kind": "text", "tissue_right": 36, "best_cell_right": 40}
    ], floored
    at_the_floor = thrice(lost(3), made_up, made_up)
    assert at_the_floor["verdict"] == "PASSED", at_the_floor
    assert at_the_floor["under_the_floor"] == [], at_the_floor
    assert thrice(made_up, lost(4), made_up)["under_the_floor"][0]["asking"] == "second"
    # ...in every kind, the ones too small for the judge to count among them: four under in
    # a kind of five fails the exam where the three together say nothing of that kind.
    tiny = thrice({"tissue": {"small": (1, 5, 4)}}, {}, {})
    assert tiny["the_three_askings_together"]["verdict"] == "PASSED", tiny
    assert tiny["verdict"] == "FAILED", tiny
    assert tiny["under_the_floor"] == [
        {"asking": "first", "kind": "small", "tissue_right": 1, "best_cell_right": 5}
    ], tiny
    assert thrice({"tissue": {"small": (2, 5, 4)}}, {}, {})["verdict"] == "PASSED"

    # What a cell's failed request is, is settled in its own asking. `shapes` answers no
    # text in two askings (it cannot do it: none right) and in the third answers one task
    # right and fails the other 39, which the judge gives it as right: 40. Over the three it
    # has 40 and not the 120 that its two askings of nothing would be lent by the third.
    def failing(pair: tuple[dict[str, Any], dict[str, Any]], *, answers: bool) -> Any:
        run, off = pair
        for row in run["rows"]:
            if (row["arm"], row["kind"]) == ("shapes", "text"):
                first = row["task"] == "text-0"
                row["status"], row["right"] = (OK, True) if answers and first else (502, False)
        return run, off

    runs = [failing(asking(n), answers=n == 2) for n in range(3)]
    handed_in, handed_in_off = [run for run, _ in runs], [off for _, off in runs]
    as_handed_in = json.dumps([handed_in, handed_in_off], sort_keys=True)
    lent = judge_thrice(handed_in, handed_in_off)
    assert json.dumps([handed_in, handed_in_off], sort_keys=True) == as_handed_in, (
        "judging must not write into anything it read"
    )
    assert lent["verdict"] == "PASSED", lent
    text = lent["the_three_askings_together"]["gates"]["sum"]["kinds"]["text"]
    assert (text["best_cell"], text["best_cell_right"]) == ("words", 120), text
    # What the settling hides in the three together is said from each asking.
    assert lent["kinds_a_cell_failed_whole_without_refusing"] == {
        "first": ["shapes / text"],
        "second": ["shapes / text"],
        "third": [],
    }, lent
    assert lent["cell_requests_that_failed_and_were_given_as_right"] == {
        "first": 0,
        "second": 0,
        "third": 39,
    }, lent
    # ...and with `words` one task short in the three, `shapes` is still not the best cell.
    short = {"cells": {"words": {"text": 13, "small": 5}}, "tissue": {"text": (13, 40, 1)}}
    runs = [failing(asking(n, **short), answers=n == 2) for n in range(3)]
    lent = judge_thrice([run for run, _ in runs], [off for _, off in runs])
    text = lent["the_three_askings_together"]["gates"]["sum"]["kinds"]["text"]
    assert text["best_cell_right"] == 40, text  # shapes: 0 + 0 + 40, and not 120
    assert text["best_cell"] == "shapes", text

    # Counts that the judge rounds up are summed asking by asking. With 36 tasks of a
    # two-cell kind an asking has to be five above the router (a tenth is 3.6, and never
    # under five): fifteen over the three, where a tenth of 108 rounded once is eleven.
    def by_the_router(above: int) -> dict[str, Any]:
        # 30 right of 36 in each asking, the router `above` under it.
        return {"tissue": {"joint-fact": (30, 36, 2)}, "router": 30 - above}

    def joint_fact_only(change: dict[str, Any]) -> dict[str, Any]:
        # The router of `_exam` is one figure for both two-cell kinds: keep `joint` above it.
        return change | {"tissue": change["tissue"] | {"joint": (36, 40, 2)}}

    near = thrice(*[joint_fact_only(by_the_router(4))] * 3)
    assert near["the_three_askings_together"]["gates"]["interstice"]["kinds"]["joint-fact"][
        "checks"
    ]["above_the_router_by_count"], "twelve above the router is above a tenth rounded once"
    assert near["counts_summed_asking_by_asking"]["checks"]["joint-fact"] == {
        "tissue_right": 90,
        "must_be_at_least": 87,
        "router_right": 78,
        "must_be_above_the_router_by": 15,
        "passes": False,
    }, near
    assert near["verdict"] == "FAILED", near
    assert thrice(*[joint_fact_only(by_the_router(5))] * 3)["verdict"] == "PASSED"

    # ...and so is how far above the best single cell. A cell with all the text and 38 of
    # the 40 masks has 234 over the three; two hundredths of 80 tasks are two in an asking,
    # six over the three, where two hundredths of 240 rounded once are five. A tissue with
    # 239 is five above, and not above enough.
    both = {"both": {"text": 40, "mask": 38}, "shapes": {"mask": 38}}
    five = thrice(
        {"cells": both, "tissue": {"mask": (39, 40, 1)}}, {"cells": both}, {"cells": both}
    )
    assert five["the_three_askings_together"]["verdict"] == "PASSED", five
    assert five["counts_summed_asking_by_asking"]["checks"]["above_the_best_single_cell"] == {
        "tissue_right": 239,
        "must_be_at_least": 240,
        "passes": False,
    }, five
    assert five["verdict"] == "FAILED", five
    assert thrice(*[{"cells": both}] * 3)["verdict"] == "PASSED"

    # Void: one asking handed in twice, as exam or as router, whichever two of the three.
    (one, one_off), (two, two_off), (three, three_off) = asking(0), asking(1), asking(2)
    for copies in ([one, one, three], [one, two, one], [one, two, two]):
        is_void(judge_thrice(copies, [one_off, two_off, three_off]), "handed in twice")
    is_void(judge_thrice([one, two, three], [one_off, two_off, two_off]), "handed in twice")
    # Void: two askings, or four.
    is_void(judge_thrice([one, two], [one_off, two_off]), "three askings")
    is_void(judge_thrice([one, two, three, asking(3)[0]], [one_off, two_off, three_off]), "three")
    # Void: another seed or bank in any one, or one nobody wrote.
    for name, value in (("seed", 2), ("bank", "c"), ("seed", None)):
        for index in range(3):
            runs = [asking(n) for n in range(3)]
            runs[index][0][name] = runs[index][1][name] = value
            void = judge_thrice([run for run, _ in runs], [off for _, off in runs])
            is_void(void, f"asking of the exam are not of one {name}")
    # Void: a task that is in one asking and not in another.
    runs = [asking(n) for n in range(3)]
    runs[2][0]["rows"] = [row for row in runs[2][0]["rows"] if row["task"] != "text-0"]
    is_void(judge_thrice([run for run, _ in runs], [off for _, off in runs]), "same arms and tasks")
    # Void: an asking the judge calls void is not mended by the other two.
    runs = [asking(n) for n in range(3)]
    broken = next(row for row in runs[1][0]["rows"] if row["arm"] == TISSUE)
    broken["status"], broken["right"] = 502, False
    is_void(
        judge_thrice([run for run, _ in runs], [off for _, off in runs]), "the second asking: 1"
    )
    # Void: a file that is not rows.
    is_void(
        judge_thrice([one, two, {"bank": "b", "seed": 1, "rows": "none"}], [one_off] * 3),
        "is not rows",
    )
    # ...or not an object at all, exam or router.
    is_void(judge_thrice([one, two, []], [one_off, two_off, three_off]), "is not rows")  # type: ignore[list-item]
    is_void(judge_thrice([one, two, three], [one_off, "x", three_off]), "is not rows")  # type: ignore[list-item]
    assert judge_thrice([[], two, three], [one_off, two_off, three_off])["bank"] is None  # type: ignore[list-item]

    # A cell that wrote nothing, as the judge of two askings reads it with the same option.
    said = "the engine answered 502: the model used its 2048 tokens and did not answer: ask"

    def spent(pair: tuple[dict[str, Any], dict[str, Any]]) -> Any:
        run, off = pair
        for row in run["rows"]:
            if (row["arm"], row["kind"]) == ("words", "joint-fact") and row["task"][-2:] != "-0":
                row["status"], row["right"], row["error"] = 502, False, said
        return run, off

    for option, passes in ((False, False), (True, True)):
        runs = [spent(asking(n)) for n in range(3)]
        told = judge_thrice(
            [run for run, _ in runs], [off for _, off in runs], empty_is_wrong=option
        )
        assert (told["verdict"] == "PASSED") is passes, (option, told)
        assert told["requests_read_as_an_answer_of_nothing"] == dict.fromkeys(
            ASKINGS, 39 * option
        ), told
    print("self-test: ok")
    return 0


def main() -> int:
    """Read the six files, judge, print and optionally write the verdict."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--exam", nargs=3, help="the three askings of measure-coverage.py")
    parser.add_argument("--router", nargs=3, help="each asking with the hand-on switched off")
    parser.add_argument(
        "--empty-is-wrong",
        action="store_true",
        help="a cell whose model spent its room and wrote no answer answered, and wrong",
    )
    parser.add_argument("--out", help="where to write the verdict as JSON")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.exam or not args.router:
        parser.error("--exam and --router are required, three files each")

    def read(path: str) -> dict[str, Any]:
        run: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
        return run

    verdict = judge_thrice(
        [read(path) for path in args.exam],
        [read(path) for path in args.router],
        empty_is_wrong=args.empty_is_wrong,
    )
    text = json.dumps(verdict, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if verdict["verdict"] == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
