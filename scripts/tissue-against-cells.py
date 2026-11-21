#!/usr/bin/env python3
"""Read a run of `measure-doubt.py` as a test of one claim: the tissue against each cell.

For every tissue door and every cell asked alone it counts the tasks both got right, the tasks
only one of them got right, the difference with its 95 % interval and the exact sign test, and
says with fixed words whether the tissue is above the cell, below it, or not told apart. Then
it writes the cases: every task the tissue lost that some cell had, by cause, and every task
the tissue had that its best cell lost, each with the question and what was answered.

    python scripts/tissue-against-cells.py --run examples/tissue-runs/test-10-local.json \\
        --bank examples/bank-verifiable-test-10.json \\
        --summary examples/tissue-runs/test-10-local-summary.json \\
        --cases examples/tissue-runs/test-10-local-cases.md
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DRAWS = 10_000
P_TOLD_APART = 0.05
SHOWN = 300

Rows = dict[str, dict[str, dict[str, Any]]]


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(
        "_" + name.replace("-", "_").removesuffix(".py"), ROOT / "scripts" / name
    )
    if spec is None or spec.loader is None:
        raise SystemExit(f"scripts/{name} cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def interval(first: list[bool], second: list[bool]) -> tuple[int, int]:
    """The 95 % interval of `first - second` in right answers, drawing tasks again in pairs."""
    rng = random.Random(1)  # noqa: S311 - a resampling, not a secret
    count = len(first)
    differences = [int(a) - int(b) for a, b in zip(first, second, strict=True)]
    totals = sorted(sum(rng.choices(differences, k=count)) for _ in range(DRAWS))
    return totals[int(DRAWS * 0.025)], totals[int(DRAWS * 0.975) - 1]


def verdict(only_tissue: int, only_cell: int, p: float) -> str:
    """The words fixed by the protocol."""
    if p < P_TOLD_APART and only_tissue > only_cell:
        return "above"
    if p < P_TOLD_APART and only_tissue < only_cell:
        return "below"
    return "not told apart"


def compare(by_arm: Rows, first: str, second: str, sign: Any) -> dict[str, Any]:
    """One arm against another, task by task."""
    tasks = sorted(by_arm[first].keys() & by_arm[second].keys())
    a = [bool(by_arm[first][task]["hit"]) for task in tasks]
    b = [bool(by_arm[second][task]["hit"]) for task in tasks]
    only_first = sum(x and not y for x, y in zip(a, b, strict=True))
    only_second = sum(y and not x for x, y in zip(a, b, strict=True))
    p = sign(only_first, only_second)
    low, high = interval(a, b)
    return {
        "tasks": len(tasks),
        "both_right": sum(x and y for x, y in zip(a, b, strict=True)),
        "only_the_first": only_first,
        "only_the_second": only_second,
        "neither": sum(not x and not y for x, y in zip(a, b, strict=True)),
        "difference": sum(a) - sum(b),
        "interval_95": [low, high],
        "p_sign_test": round(p, 4),
        "the_first_is": verdict(only_first, only_second, p),
    }


def cause(row: dict[str, Any], right_alone: list[str], task: dict[str, Any], judge: Any) -> str:
    """Why the tissue lost a task that a cell asked alone had."""
    if row["status"] != 200:
        return "no cell answered"
    proposed = {model for model, group in row.get("proposed") or [] if group is not None}
    if proposed and not proposed & set(right_alone):
        return "the cell that knew was not asked, or did not answer"
    offered = any(judge(task, str(answer)) for answer in row.get("answers") or [] if answer)
    path = row.get("composition")
    if not offered:
        return "the cell that knew alone answered otherwise inside the tissue"
    if path == "chosen":
        return "chose the wrong voice"
    if path == "reconciled":
        return "looking again ended on a wrong answer"
    return f"the cells agreed on a wrong answer ({path})"


def _shown(text: Any) -> str:
    flat = " ".join(str(text or "").split())
    return flat if len(flat) <= SHOWN else flat[:SHOWN] + " […]"


def _tissue_line(row: dict[str, Any]) -> str:
    mark = "right" if row["hit"] else "wrong"
    how = f"{row.get('composition')}, {row['generations']} generations, {mark}"
    return f"- **The tissue** ({how}): {_shown(row['text'])}"


def _case(task: dict[str, Any], arms: dict[str, dict[str, Any]], door: str) -> list[str]:
    row = arms[door]
    lines = [
        f"#### `{task['id']}` · {task.get('categoria', '')}",
        "",
        f"- **Question:** {_shown(task['prompt'])}",
        f"- **Expected:** `{_shown(task['referencia'])}`",
    ]
    for arm, answer in arms.items():
        if arm.startswith("cell:") and "#" not in arm:
            mark = "right" if answer["hit"] else "wrong"
            lines.append(
                f"- `{arm.removeprefix('cell:')}` alone ({mark}): {_shown(answer['text'])}"
            )
    groups = Counter(group for _, group in row.get("proposed") or [] if group is not None)
    inside = "; ".join(
        f"{count} cell(s): {_shown(answer)}"
        for (_, count), answer in zip(
            sorted(groups.items()), row.get("answers") or [], strict=False
        )
    )
    lines += [
        f"- **Inside the tissue:** {inside or 'not reported'}",
        _tissue_line(row),
        "",
    ]
    return lines


def cases(run: dict[str, Any], bank: dict[str, Any], judge: Any, best: str) -> tuple[str, dict]:
    """The file of cases, and the losses of each door counted by cause."""
    tasks = {task["id"]: task for task in bank["tareas"]}
    by_task: dict[str, dict[str, dict[str, Any]]] = {}
    for row in run["rows"]:
        by_task.setdefault(row["task"], {})[row["arm"]] = row
    doors = [arm for arm in run["arms"] if arm.startswith("door:")]
    cells = [arm for arm in run["arms"] if arm.startswith("cell:") and "#" not in arm]
    out = [f"# Cases · {run['bank']}", ""]
    counted: dict[str, Any] = {}
    for door in doors:
        lost: dict[str, list[str]] = {}
        won: list[str] = []
        for task, arms in sorted(by_task.items()):
            right_alone = [cell.removeprefix("cell:") for cell in cells if arms[cell]["hit"]]
            if not arms[door]["hit"] and right_alone:
                why = cause(arms[door], right_alone, tasks[task], judge)
                lost.setdefault(why, []).append(task)
            if arms[door]["hit"] and not arms[best]["hit"]:
                won.append(task)
        counted[door] = {
            "lost_although_a_cell_had_it": {why: len(found) for why, found in lost.items()},
            "won_where_the_best_cell_lost": len(won),
        }
        out += [f"## `{door}`", ""]
        out += [f"### Right where the best cell alone (`{best}`) was wrong: {len(won)}", ""]
        for task in won:
            out += _case(tasks[task], by_task[task], door)
        for why, found in sorted(lost.items(), key=lambda item: -len(item[1])):
            out += [f"### Lost although a cell alone had it — {why}: {len(found)}", ""]
            for task in found:
                out += _case(tasks[task], by_task[task], door)
    return "\n".join(out) + "\n", counted


def read(run: dict[str, Any], bank: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """The summary of a run and its file of cases."""
    judge = _load("build-verifiable-bank.py").judge
    sign = _load("measure-tissue.py")._sign_test  # noqa: SLF001
    by_arm: Rows = {}
    for row in run["rows"]:
        by_arm.setdefault(row["arm"], {})[row["task"]] = row
    cells = [arm for arm in by_arm if arm.startswith("cell:") and "#" not in arm]
    doors = [arm for arm in by_arm if arm.startswith("door:")]
    arms = {}
    for arm, answered in by_arm.items():
        count = len(answered)
        arms[arm] = {
            "right": sum(row["hit"] for row in answered.values()),
            "of": count,
            "failed_to_answer": sum(row["status"] != 200 for row in answered.values()),
            "generations_per_question": round(
                sum(row["generations"] for row in answered.values()) / count, 2
            ),
            "seconds_per_question": round(
                sum(row.get("seconds") or 0 for row in answered.values()) / count, 2
            ),
        }
    best = max(cells, key=lambda cell: arms[cell]["right"])
    text, counted = cases(run, bank, judge, best)
    tasks = sorted(next(iter(by_arm.values())))
    summary = {
        "_generated_by": "python scripts/tissue-against-cells.py",
        "run": run.get("bank"),
        "tasks": len(tasks),
        "arms": arms,
        "best_cell": best,
        "at_least_one_cell_right": sum(any(by_arm[c][t]["hit"] for c in cells) for t in tasks),
        "a_cell_against_itself": {
            cell: compare(by_arm, cell, f"{cell}#2", sign)
            for cell in cells
            if f"{cell}#2" in by_arm
        },
        "tissue_against_each_cell": {
            door: {cell: compare(by_arm, door, cell, sign) for cell in cells} for door in doors
        },
        "how_the_tissue_answered": {
            door: {
                path: {
                    "tasks": sum(row.get("composition") == path for row in by_arm[door].values()),
                    "right": sum(
                        row["hit"]
                        for row in by_arm[door].values()
                        if row.get("composition") == path
                    ),
                }
                for path in sorted({str(row.get("composition")) for row in by_arm[door].values()})
            }
            for door in doors
        },
        "cases": counted,
    }
    return summary, text


def self_test() -> int:
    """The counting and the words, on rows written by hand."""
    assert verdict(30, 10, 0.002) == "above"
    assert verdict(10, 30, 0.002) == "below"
    assert verdict(12, 10, 0.8) == "not told apart"
    assert interval([True] * 10, [True] * 10) == (0, 0)
    low, high = interval([True] * 40, [False] * 40)
    assert (low, high) == (40, 40)
    task = {"id": "t", "prompt": "2+2", "referencia": "4"}

    def judge(_task: dict[str, Any], answer: str) -> bool:
        return answer.strip() == "4"

    row = {"status": 200, "proposed": [["a", 0], ["b", 1]], "answers": ["5", "4"]}
    assert cause(row | {"composition": "chosen"}, ["b"], task, judge) == "chose the wrong voice"
    assert cause(row | {"composition": "chosen"}, ["c"], task, judge).startswith(
        "the cell that knew was"
    )
    alone = row | {"answers": ["5", "6"], "composition": "chosen"}
    assert cause(alone, ["b"], task, judge).startswith("the cell that knew alone")
    assert cause({"status": 502}, ["b"], task, judge) == "no cell answered"
    print("self-test: ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run")
    parser.add_argument("--bank")
    parser.add_argument("--summary")
    parser.add_argument("--cases")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    run = json.loads(Path(args.run).read_text("utf-8"))
    bank = json.loads(Path(args.bank).read_text("utf-8"))
    summary, text = read(run, bank)
    if args.summary:
        Path(args.summary).write_text(json.dumps(summary, ensure_ascii=False, indent=1), "utf-8")
    if args.cases:
        Path(args.cases).write_text(text, "utf-8")
    shown = {key: summary[key] for key in ("arms", "best_cell", "tissue_against_each_cell")}
    print(json.dumps(shown, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
