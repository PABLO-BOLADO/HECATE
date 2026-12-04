"""Judges an exam of the tissue that was asked twice: both askings have to pass.

One cell answers the same task differently in two requests, and in the exam of bank 51 that
was the size of what the sum was lost by (report, 23.110). So the exam after it is asked
twice: the same bank and seed, every arm and every task, two whole askings, each begun as the
first one was. This script reads the four files (each asking, and each asking's router) and
says PASSED, FAILED or VOID. It asks nothing of any node and changes nothing.

How two askings count was decided before any of them was asked (report, 23.112), by four
voices each apart: **each asking is judged by itself, by `scripts/judge-three-gates.py` as it
stands, and the exam passes only if both pass.** That judge is loaded from beside this file
and is not touched: the rules are its constants, and its digest is written into the verdict.
An asking is a whole exam with every task asked once, as that judge reads it; nothing is
joined, averaged or chosen, and neither asking is asked again.

What that gives and what it does not, said here so that nobody finds it later: a tissue that
is level with its best cell passes each asking with some chance and both with less. Asking
twice does not make the exam easier, and was not meant to: a pass that holds twice is not
one lucky draw of a cell that varies.

VOID, and nothing is said of the gates: either asking void by the judge (a void asking is
not mended by the other); the two askings not of one bank, one seed, one set of arms and one
set of tasks; the two exams, or the two routers, being the same answers (one run handed in
twice: each of the four files is a run of its own, and two real runs never agree in every
time).

`--empty-is-wrong` is one rule on what a cell's failed request is, proposed in 23.112 and
the owner's to sign; without the option the judge's own rule stands in full. The judge gives
a cell every failed request of a kind in which it answered something, as RIGHT, so that a
cell cannot look worse than it is by failing; in the exam of bank 51 that named as best
cell of a kind a cell with nothing right in it, whose model had spent the room it was given
and written no answer 35 times of 36. With the option, a request the node says ended that
way (`WROTE_NOTHING`, looked for in the row's `error`) is read as what it is, an answer of nothing:
answered, and wrong. A request lost on the way, out of time or refused stays the judge's:
given as right. A row that keeps no `error` is never touched, so a file written before the
harness kept it is judged as it always was.

Printed beside the verdict and deciding nothing: how often each arm differs from itself
between the two askings, kind by kind; and what the judge would say of the two askings read
as one file with every task standing twice.

    python scripts/judge-asked-twice.py --exam first.json second.json \
        --router first-off.json second-off.json [--empty-is-wrong]
    python scripts/judge-asked-twice.py --self-test
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
JUDGE_FILE = "judge-three-gates.py"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    assert spec is not None, file
    assert spec.loader is not None, file
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


JUDGE = _load("judge_three_gates", JUDGE_FILE)
OK = JUDGE.OK

ASKINGS = ("first", "second")
#: What the node says of a model that spent the room it was given and wrote no answer
#: (`mesh-worker-net`, the backend that speaks to a model over a network).
WROTE_NOTHING = re.compile(r"the model used its [0-9]+ tokens and did not answer")


def _tasks(run: dict[str, Any]) -> set[tuple[str, str, str]]:
    return {(row["arm"], row["kind"], row["task"]) for row in run["rows"]}


def _same_answers(one: dict[str, Any], other: dict[str, Any]) -> bool:
    """Whether two files hold the same rows, time and all: one run handed in twice.

    By what the rows say and not by how they are spelt: a time written `1` in one file and
    `1.0` in the other is one time (an outside reader, 23.112).
    """

    def said(run: dict[str, Any]) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
        by: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
        for row in run["rows"]:
            by.setdefault((row["arm"], row["kind"], row["task"]), []).append(row)
        return by

    return said(one) == said(other)


def void_because(askings: list[dict[str, Any]], what: str) -> list[str]:
    """Why two files are not one thing asked twice, if they are not."""
    if not all(JUDGE._well_formed(run.get("rows")) for run in askings):  # noqa: SLF001
        return [f"a file of {what} is not rows of arm, kind, task, status and right or wrong"]
    first, second = askings
    why = [
        f"the two askings of {what} are not of one {name}"
        for name in ("bank", "seed")
        if first.get(name) is None or first.get(name) != second.get(name)
    ]
    if _tasks(first) != _tasks(second):
        why.append(f"the two askings of {what} are not of the same arms and tasks")
    if _same_answers(first, second):
        why.append(f"the two askings of {what} are the same answers: one asking, handed in twice")
    return why


def an_answer_of_nothing(run: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """The run with every request of a cell that wrote nothing read as answered and wrong."""
    rows, read = [], 0
    for row in run["rows"]:
        wrote_nothing = (
            row["arm"] != JUDGE.TISSUE
            and row["status"] not in (OK, JUDGE.CANNOT)
            and WROTE_NOTHING.search(str(row.get("error") or "")) is not None
        )
        read += wrote_nothing
        rows.append(row | {"status": OK, "right": False} if wrote_nothing else row)
    return run | {"rows": rows}, read


def joined(askings: list[dict[str, Any]]) -> dict[str, Any]:
    """The two askings as one file: every task twice, named by its asking."""
    rows = [
        row | {"task": f"{row['task']} ({which} asking)"}
        for which, run in zip(ASKINGS, askings, strict=True)
        for row in run["rows"]
    ]
    return {"bank": askings[0].get("bank"), "seed": askings[0].get("seed"), "rows": rows}


def differs_from_itself(askings: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, int]]]:
    """By arm and kind: tasks answered both times, and those right once and wrong once."""
    first, second = (
        {(row["arm"], row["kind"], row["task"]): row for row in run["rows"]} for run in askings
    )
    out: dict[str, dict[str, dict[str, int]]] = {}
    for key in sorted(first):
        one, other = first[key], second.get(key)
        if other is None or one["status"] != OK or other["status"] != OK:
            continue
        arm, kind, _ = key
        count = out.setdefault(arm, {}).setdefault(
            kind, {"answered_both_times": 0, "right_then_wrong": 0, "wrong_then_right": 0}
        )
        count["answered_both_times"] += 1
        count["right_then_wrong"] += one["right"] and not other["right"]
        count["wrong_then_right"] += other["right"] and not one["right"]
    return out


def _in_short(verdict: dict[str, Any]) -> dict[str, Any]:
    return {
        "verdict": verdict["verdict"],
        "void_because": verdict["void_because"],
        "gates": {name: gate["passes"] for name, gate in verdict.get("gates", {}).items()},
    }


def judge_twice(
    exams: list[dict[str, Any]], routers: list[dict[str, Any]], *, empty_is_wrong: bool = False
) -> dict[str, Any]:
    """Each asking judged by itself, and the exam passed only if both are."""
    digest = hashlib.sha256((HERE / JUDGE_FILE).read_bytes()).hexdigest()
    verdict: dict[str, Any] = {
        "_generated_by": "python scripts/judge-asked-twice.py"
        + (" --empty-is-wrong" if empty_is_wrong else ""),
        "judged_by": JUDGE_FILE,
        "judge_sha256": digest,
        "rules": JUDGE.RULES,
        "asked": 2,
        "how_two_askings_count": "each judged by itself; both have to pass",
        "a_cell_that_wrote_nothing": "answered, and wrong"
        if empty_is_wrong
        else "a failed request, as the judge reads it",
        "bank": exams[0].get("bank"),
        "seed": exams[0].get("seed"),
        "void_because": [],
        "verdict": "VOID",
    }
    void = void_because(exams, "the exam") + void_because(routers, "the router")
    if not void and (exams[0].get("bank"), exams[0].get("seed")) != (
        routers[0].get("bank"),
        routers[0].get("seed"),
    ):
        void.append("the router is not of the bank and seed of the exam")
    if void:
        return verdict | {"void_because": void}
    read = [0, 0]
    if empty_is_wrong:
        # Into a list of its own: what the caller handed in is left as it was.
        (first, read[0]), (second, read[1]) = map(an_answer_of_nothing, exams)
        exams = [first, second]
        # One asking handed in twice, once as it was written and once already read so.
        if _same_answers(first, second):
            return verdict | {
                "void_because": [
                    "the two askings of the exam are the same answers: one asking, handed in twice"
                ]
            }
    each = [JUDGE.judge(exam, router) for exam, router in zip(exams, routers, strict=True)]
    for which, alone in zip(ASKINGS, each, strict=True):
        void.extend(f"the {which} asking: {why}" for why in alone["void_because"])
    beside = {
        "requests_read_as_an_answer_of_nothing": dict(zip(ASKINGS, read, strict=True)),
        "an_arm_differs_from_itself_and_it_decides_nothing": differs_from_itself(exams),
    }
    if void:
        return verdict | {"void_because": void}
    return (
        verdict
        | {"verdict": "PASSED" if all(a["verdict"] == "PASSED" for a in each) else "FAILED"}
        | beside
        | {
            "read_as_one_file_and_it_decides_nothing": _in_short(
                JUDGE.judge(joined(exams), joined(routers))
            ),
            "each_asking": dict(zip(ASKINGS, each, strict=True)),
        }
    )


def self_test() -> int:  # noqa: PLR0915
    """Two askings written by hand: both have to pass, and every way the pair is void."""
    exam = JUDGE._exam  # noqa: SLF001

    def another(**changed: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        """A second asking: the same tasks, and never the same time as the first."""
        second, second_off = exam(**changed)
        for row in second["rows"] + second_off["rows"]:
            row["seconds"] = 1.5
        return second, second_off

    def is_void(told: dict[str, Any], saying: str) -> None:
        assert told["verdict"] == "VOID", told
        assert saying in told["void_because"][0], told
        assert "each_asking" not in told, told

    def twice(one: dict[str, Any], other: dict[str, Any], **how: Any) -> dict[str, Any]:
        (first, first_off), (second, second_off) = exam(**one), another(**other)
        return judge_twice([first, second], [first_off, second_off], **how)

    good = twice({}, {})
    assert good["verdict"] == "PASSED", good
    assert good["asked"] == 2, good
    untouched = hashlib.sha256((HERE / JUDGE_FILE).read_bytes()).hexdigest()
    assert good["judge_sha256"] == untouched, "the digest is of the judge that was loaded"
    assert good["rules"] is JUDGE.RULES, good
    assert [alone["verdict"] for alone in good["each_asking"].values()] == ["PASSED"] * 2
    assert good["each_asking"]["first"]["gates"]["sum"]["kinds"]["text"]["tasks"] == 40

    # One asking under its best cell by one task fails the exam, whichever asking it is.
    under = {"tissue": {"text": (39, 40, 1)}}
    for one, other, which in (({}, under, "second"), (under, {}, "first")):
        failed = twice(one, other)
        assert failed["verdict"] == "FAILED", failed
        assert failed["each_asking"][which]["verdict"] == "FAILED"
        assert {alone["verdict"] for alone in failed["each_asking"].values()} == {
            "PASSED",
            "FAILED",
        }
    assert twice(under, under)["verdict"] == "FAILED"

    # A task lost by the tissue in one asking and by its best cell in the other: read as one
    # file the two are level, and that reading decides nothing. The first asking failed.
    level = twice(under, {"cells": {"words": {"text": 39, "small": 5}}})
    assert level["verdict"] == "FAILED", level
    assert level["read_as_one_file_and_it_decides_nothing"]["verdict"] == "PASSED", level
    differs = level["an_arm_differs_from_itself_and_it_decides_nothing"]
    assert differs["words"]["text"] == {
        "answered_both_times": 40,
        "right_then_wrong": 1,
        "wrong_then_right": 0,
    }, differs
    assert differs[JUDGE.TISSUE]["text"]["wrong_then_right"] == 1
    assert differs["shapes"]["mask"]["right_then_wrong"] == 0

    # Void: one asking handed in twice.
    first, first_off = exam()
    same = judge_twice([first, first], [first_off, first_off])
    is_void(same, "handed in twice")
    # ...and it is one asking whatever way its times are spelt.
    spelt, spelt_off = exam()
    for row in spelt["rows"] + spelt_off["rows"]:
        row["seconds"] = 1
    assert json.dumps(spelt) != json.dumps(first), "the copy is spelt another way"
    is_void(judge_twice([first, spelt], [first_off, spelt_off]), "handed in twice")

    # Void: another seed, another bank, a seed nobody wrote; a router of another seed.
    for name, value in (("seed", 2), ("bank", "c"), ("seed", None)):
        # The second asking and its router agree with each other, and not with the first.
        second, second_off = another()
        second[name] = second_off[name] = value
        void = judge_twice([first, second], [first_off, second_off])
        is_void(void, f"the two askings of the exam are not of one {name}")
    # Two askings neither of which says its seed are not known to be of one seed.
    (second, second_off), (unsaid, unsaid_off) = another(), exam()
    second["seed"] = unsaid["seed"] = second_off["seed"] = unsaid_off["seed"] = None
    is_void(
        judge_twice([unsaid, second], [unsaid_off, second_off]),
        "the two askings of the exam are not of one seed",
    )
    (second, second_off), (_, another_off) = another(), exam()
    second_off["seed"] = another_off["seed"] = 2
    void = judge_twice([first, second], [another_off, second_off])
    assert void["void_because"] == ["the router is not of the bank and seed of the exam"], void

    # Void: a task that is in one asking and not in the other, of the exam or of the router.
    second, second_off = another()
    second["rows"] = [row for row in second["rows"] if row["task"] != "text-0"]
    void = judge_twice([first, second], [first_off, second_off])
    is_void(void, "same arms and tasks")
    second, second_off = another()
    second_off["rows"][0]["task"] = "another"
    void = judge_twice([first, second], [first_off, second_off])
    assert void["void_because"] == [
        "the two askings of the router are not of the same arms and tasks"
    ], void

    # Void: an asking the judge calls void is not mended by the other.
    second, second_off = another()
    broken = next(row for row in second["rows"] if row["arm"] == JUDGE.TISSUE)
    broken["status"], broken["right"] = 502, False
    void = judge_twice([first, second], [first_off, second_off])
    is_void(void, "the second asking: 1 requests")

    # Void: a file that is not rows.
    void = judge_twice([first, {"bank": "b", "seed": 1, "rows": "none"}], [first_off, first_off])
    is_void(void, "is not rows")

    # A cell that wrote nothing. `words` answers one task of the kind `joint-fact`, wrong,
    # and on the other 39 its model spends its room and writes no answer. As the judge reads
    # it those 39 are given as right, the cell is not under the tissue's 34, and the kind
    # fails; read as answers of nothing the cell has none right and the kind passes.
    def spent(pair: tuple[dict[str, Any], dict[str, Any]], why: str | None) -> Any:
        run, off = pair
        for row in run["rows"]:
            if (row["arm"], row["kind"]) == ("words", "joint-fact") and row["task"][-2:] != "-0":
                row["status"], row["right"], row["error"] = 502, False, why
        return run, off

    said = "the engine answered 502: the model used its 2048 tokens and did not answer: ask"
    for why, option, passes in (
        (said, False, False),
        (said, True, True),
        ("the engine did not answer in 60000 ms", True, False),
        ("it spent no tokens and did not answer in time", True, False),
        (None, True, False),
    ):
        (first, first_off), (second, second_off) = spent(exam(), why), spent(another(), why)
        handed_in, handed_in_off = [first, second], [first_off, second_off]
        as_handed_in = json.dumps([handed_in, handed_in_off], sort_keys=True)
        told = judge_twice(handed_in, handed_in_off, empty_is_wrong=option)
        assert handed_in[0] is first, "judging must not put another run in the caller's list"
        assert handed_in[1] is second, "judging must not put another run in the caller's list"
        assert json.dumps([handed_in, handed_in_off], sort_keys=True) == as_handed_in, (
            "judging must not write into anything it read"
        )
        kind = told["each_asking"]["first"]["gates"]["interstice"]["kinds"]["joint-fact"]
        assert kind["passes"] is passes, (why, option, kind)
        assert (told["verdict"] == "PASSED") is passes, (why, option)
        given = told["each_asking"]["first"]["cell_requests_that_failed_and_were_given_as_right"]
        assert given == (0 if passes else 39), (why, option, given)
        read = told["requests_read_as_an_answer_of_nothing"]
        assert read == {"first": 39 * passes, "second": 39 * passes}, read
    # One asking handed in twice, once as written and once with its rows already read as
    # answers of nothing: the two are the same answers once both are read so.
    (first, first_off), (_, second_off) = spent(exam(), said), another()
    already, _ = an_answer_of_nothing(first)
    is_void(
        judge_twice([first, already], [first_off, second_off], empty_is_wrong=True),
        "handed in twice",
    )
    # The tissue's own failed request is never read as an answer: the asking stays void.
    (first, first_off), (second, second_off) = exam(), another()
    broken = next(row for row in first["rows"] if row["arm"] == JUDGE.TISSUE)
    broken["status"], broken["right"], broken["error"] = 502, False, said
    void = judge_twice([first, second], [first_off, second_off], empty_is_wrong=True)
    assert void["verdict"] == "VOID", void

    # Read as one file the two askings are every task twice and nothing else.
    second, _ = another()
    both_rows = joined([exam()[0], second])["rows"]
    assert len({(row["arm"], row["kind"], row["task"]) for row in both_rows}) == len(both_rows)
    assert len(both_rows) == 2 * len(second["rows"])
    print("self-test: ok")
    return 0


def main() -> int:
    """Read the four files, judge, print and optionally write the verdict."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--exam", nargs=2, help="the two askings of measure-coverage.py")
    parser.add_argument("--router", nargs=2, help="each asking with the hand-on switched off")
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
        parser.error("--exam and --router are required, two files each")

    def read(path: str) -> dict[str, Any]:
        run: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
        return run

    verdict = judge_twice(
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
