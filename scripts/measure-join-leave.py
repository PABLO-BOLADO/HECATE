#!/usr/bin/env python3
"""A cell added to a tissue that is running, and a cell told to leave it: what the tissue answers.

The vision's point 10: adding a cell cannot make the tissue worse. Until now it was asked by
stopping a tissue and starting another with a different list of cells. Here the tissue is
started once (`hecate-node up --cells FILE --without NAME`) and never stopped:

    A   the tasks, asked of the tissue
        a cell is added (`up --cells FILE --only NAME`), tasks asked while it joins
    B   the same tasks
        a cell is told to leave (`hecate-node leave`), tasks asked while it goes
    C   the same tasks

and, all the while, a cell of the tissue is asked a short question by the name of its own
model every few seconds: its local output. What passes was written before the first run
(report 23.83) and is in `CRITERION`; this script prints each number against it. The point
added in 23.86, that a question about a picture goes first to the cell that answered them
before the addition, is read as 23.104 fixed it before its run ([`pictures_put_first`]).
What the cards hold at the end and the faults of a driver are not seen from here: the
script that runs this writes them down.

    python scripts/measure-join-leave.py --node http://127.0.0.1:8080 --binary hecate-node \\
        --cells-file cells.json --add smolvlm --leave coder --up-args "--models-dir … --engine …" \\
        --bank examples/bank-verifiable-test-44.json --per-kind 8 --out join-leave.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shlex
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FIRST_DOOR = 8080

# What passes, decided by four and written before the run (report 23.83).
CRITERION = {
    "requests_failed": 0,
    "right_before_and_wrong_after_the_addition": 0,
    "tasks_under_after_the_removal": 1,
    "generations_against_before": 1.2,
    "added_cell_asked_within_s": 10.0,
    "removed_cell_not_asked_after_s": 15.0,
    "local_probes_unanswered": 0,
}


def _coverage() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_measure_coverage", ROOT / "scripts" / "measure-coverage.py"
    )
    if spec is None or spec.loader is None:
        raise SystemExit("scripts/measure-coverage.py cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def get(url: str, headers: dict[str, str]) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers=headers),
            timeout=10,
        ) as reply:
            return json.loads(reply.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return {}


def nodes_of(node: str, headers: dict[str, str]) -> set[str]:
    """The names of the cells the door counts in the tissue now."""
    listed = get(f"{node.rstrip('/')}/v1/tissue/catalogue", headers).get("cells") or []
    return {str(cell.get("node")) for cell in listed}


def wait_until(test: Any, within: float) -> float | None:
    """Seconds until `test()` holds, or `None` when it never does within `within`."""
    started = time.monotonic()
    while time.monotonic() - started < within:
        if test():
            return round(time.monotonic() - started, 2)
        time.sleep(0.25)
    return None


def per_kind(tasks: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    """The first `count` tasks of every kind, the kinds in turn so that each phase mixes them."""
    by: dict[str, list[dict[str, Any]]] = {}
    for task in tasks:
        if len(by.setdefault(task["kind"], [])) < count:
            by[task["kind"]].append(task)
    mixed = []
    for position in range(count):
        mixed += [kind[position] for kind in by.values() if position < len(kind)]
    return mixed


def counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Right answers and generations of one phase, whole and by kind."""
    out: dict[str, Any] = {"by_kind": {}}
    for row in rows:
        kind = out["by_kind"].setdefault(row["kind"], {"right": 0, "of": 0})
        kind["right"] += row["right"]
        kind["of"] += 1
    spent = [row.get("generations") or 0 for row in rows]
    out["right"] = sum(row["right"] for row in rows)
    out["of"] = len(rows)
    out["failed"] = sum(row["status"] != 200 for row in rows)
    out["generations_a_task"] = round(sum(spent) / max(1, len(spent)), 3)
    return out


def flips(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, list[str]]:
    """The tasks right before and wrong after, and the other way."""
    was = {row["task"]: row["right"] for row in before}
    return {
        "right_then_wrong": [r["task"] for r in after if was.get(r["task"]) and not r["right"]],
        "wrong_then_right": [r["task"] for r in after if not was.get(r["task"]) and r["right"]],
    }


#: A question about a picture, by the kind the harness gives it.
PICTURE = "picture"
#: Every phase from the moment the cell begins to join.
AFTER_THE_ADDITION = ("while_joining", "added", "while_going", "removed")


def pictures_put_first(rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Whether every picture, after the addition, went first to a cell that answered them before.

    Point 8 of the report's 23.86, read as 23.104 fixed it before its run. "Put first to" is
    the first cell the answer names as asked. "The cell that was answering them before" is
    every cell that is first on a picture in the phase before. A picture put to nobody
    counts against; with no picture asked before, or none after, nothing is shown
    and it does not hold. It does not ask that the added cell be used: it asks that a cell
    of which nothing is checked is not put before one that is.
    """

    def first(row: dict[str, Any]) -> str | None:
        asked = row.get("proposed_by") or []
        return str(asked[0]) if asked else None

    def pictures(phase: str) -> list[dict[str, Any]]:
        return [row for row in rows.get(phase, []) if row["kind"] == PICTURE]

    before = {first(row) for row in pictures("before")} - {None}
    lost = [
        {"phase": phase, "task": row["task"], "put_first_to": first(row), "right": row["right"]}
        for phase in AFTER_THE_ADDITION
        for row in pictures(phase)
        if first(row) not in before
    ]
    after = sum(len(pictures(phase)) for phase in AFTER_THE_ADDITION)
    return {
        "answering_before": sorted(str(cell) for cell in before),
        "asked_before": len(pictures("before")),
        "asked_after": after,
        "not_put_first_to_them": lost,
        "holds": bool(before) and after > 0 and not lost,
    }


def judge(found: dict[str, Any]) -> dict[str, bool]:
    """Each number of the run against what was written."""
    a, b, c = (found["phases"][name] for name in ("before", "added", "removed"))
    failed = sum(
        phase["failed"] for phase in found["phases"].values()
    )  # the tasks asked while a cell joined or went are phases too
    base = max(a["generations_a_task"], 1e-9)
    limit = CRITERION["generations_against_before"]
    return {
        "no_request_failed": failed == CRITERION["requests_failed"],
        "nothing_right_before_is_wrong_after_the_addition": len(
            found["addition"]["right_then_wrong"]
        )
        == CRITERION["right_before_and_wrong_after_the_addition"],
        "after_the_removal_at_most_one_task_under": a["right"] - c["right"]
        <= CRITERION["tasks_under_after_the_removal"],
        "generations_within_the_limit": b["generations_a_task"] <= limit * base
        and c["generations_a_task"] <= limit * base,
        "the_added_cell_is_counted_in_time": found["joined_after_s"] is not None
        and found["joined_after_s"] <= CRITERION["added_cell_asked_within_s"],
        "the_removed_cell_is_out_in_time": found["gone_after_s"] is not None
        and found["gone_after_s"] <= CRITERION["removed_cell_not_asked_after_s"]
        and not found["asked_of_the_removed_cell_afterwards"],
        "the_local_output_always_answered": found["local"]["unanswered"]
        == CRITERION["local_probes_unanswered"],
        "pictures_go_first_to_the_cell_that_answered_them_before": bool(found["pictures"]["holds"]),
    }


def self_test() -> int:
    """The counting and the judging, on rows written by hand."""

    def row(task: str, right: int, spent: int = 1, status: int = 200) -> dict[str, Any]:
        return {
            "kind": task[0],
            "task": task,
            "right": bool(right),
            "generations": spent,
            "status": status,
        }

    before = [row("r1", 1), row("r2", 0), row("p1", 1)]
    added = [row("r1", 1), row("r2", 1), row("p1", 0, 2)]
    assert counts(before) == {
        "by_kind": {"r": {"right": 1, "of": 2}, "p": {"right": 1, "of": 1}},
        "right": 2,
        "of": 3,
        "failed": 0,
        "generations_a_task": 1.0,
    }
    assert flips(before, added) == {"right_then_wrong": ["p1"], "wrong_then_right": ["r2"]}
    mixed = per_kind([{"kind": k, "id": f"{k}{i}"} for k in ("a", "b") for i in range(3)], 2)
    assert [task["id"] for task in mixed] == ["a0", "b0", "a1", "b1"]
    found = {
        "phases": {
            "before": counts(before),
            "added": counts(added),
            "removed": counts(before),
            "while_joining": counts([row("r1", 1, 1, 502)]),
        },
        "addition": flips(before, added),
        "joined_after_s": 4.0,
        "gone_after_s": None,
        "asked_of_the_removed_cell_afterwards": [],
        "local": {"unanswered": 0},
        "pictures": {"holds": True},
    }
    verdict = judge(found)
    assert verdict == {
        "no_request_failed": False,
        "nothing_right_before_is_wrong_after_the_addition": False,
        "after_the_removal_at_most_one_task_under": True,
        "generations_within_the_limit": False,
        "the_added_cell_is_counted_in_time": True,
        "the_removed_cell_is_out_in_time": False,
        "the_local_output_always_answered": True,
        "pictures_go_first_to_the_cell_that_answered_them_before": True,
    }, verdict

    def seen(asked: list[str] | None, task: str = "p-1") -> dict[str, Any]:
        return {"kind": PICTURE, "task": task, "proposed_by": asked, "right": True}

    words = {"kind": "reasoning", "task": "r-1", "proposed_by": ["new"], "right": True}
    held = pictures_put_first(
        {
            "before": [seen(["eyes"])],
            "added": [seen(["eyes", "new"]), words],
            "removed": [seen(["eyes"])],
        }
    )
    assert held["holds"], held
    assert (held["answering_before"], held["asked_after"]) == (["eyes"], 2), held
    # Put first to the cell that joined, to nobody, or with no word of who was asked.
    for spoilt in (seen(["new", "eyes"]), seen([]), seen(None)):
        lost = pictures_put_first(
            {"before": [seen(["eyes"])], "while_joining": [spoilt], "added": [seen(["eyes"])]}
        )
        assert not lost["holds"], spoilt
        assert [row["phase"] for row in lost["not_put_first_to_them"]] == ["while_joining"], lost
    # Nothing shown is not something that holds: no picture before, or none after.
    assert not pictures_put_first({"before": [], "added": [seen(["eyes"])]})["holds"]
    assert not pictures_put_first({"before": [seen(["eyes"])], "added": [words]})["holds"]
    found["pictures"] = {"holds": False}
    assert not judge(found)["pictures_go_first_to_the_cell_that_answered_them_before"]
    # After the removal: one task under the count before holds, two do not.
    for removed, holds in (([row("r1", 1), row("r2", 0), row("p1", 0)], True), ([], False)):
        found["phases"]["removed"] = counts(removed)
        assert judge(found)["after_the_removal_at_most_one_task_under"] is holds, removed
    print("self-test: ok")
    return 0


def main() -> int:  # noqa: PLR0915
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--node", help="the door: a cell of the tissue that stays")
    parser.add_argument("--binary", default="hecate-node")
    parser.add_argument("--cells-file", help="the file the tissue was started from")
    parser.add_argument("--add", help="the cell of the file that was left out and is added")
    parser.add_argument("--leave", help="the cell of the file that is told to leave")
    parser.add_argument("--up-args", default="", help="what follows `--cells FILE` for `--only`")
    parser.add_argument("--local-model", help="the model of the door's own cell, for its output")
    parser.add_argument("--local-every-s", type=float, default=10.0)
    parser.add_argument("--per-kind", type=int, default=8)
    parser.add_argument(
        "--while-changing", type=int, default=6, help="tasks asked as a cell joins or goes"
    )
    parser.add_argument("--out", default="join-leave.json")
    parser.add_argument("--self-test", action="store_true")
    # What `measure-coverage.py` makes its tasks from.
    parser.add_argument("--bank", default=str(ROOT / "examples" / "bank-verifiable-test-10.json"))
    parser.add_argument("--per-family", type=int, default=20)
    parser.add_argument("--facts", nargs="*", default=[])
    parser.add_argument("--facts-taught-every", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--pictures-per-family", type=int, default=12)
    parser.add_argument("--masks", type=int, default=12)
    parser.add_argument("--actions", type=int, default=0)
    parser.add_argument("--joint", type=int, default=0)
    parser.add_argument("--vectors", type=int, default=0)
    parser.add_argument("--token", default="")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    cover = _coverage()
    if args.token:
        cover.TOKEN.append(args.token)
    headers = cover.headers()
    names = [cell["name"] for cell in json.loads(Path(args.cells_file).read_text("utf-8"))["cells"]]
    door_of = {name: f"http://127.0.0.1:{FIRST_DOOR + index}" for index, name in enumerate(names)}
    tasks = per_kind(cover.tasks_of(args), args.per_kind)
    extra = tasks[: args.while_changing]

    def ask(some: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [cover.ask_task(args.node, cover.TISSUE, task) for task in some]

    # The local output of the door's own cell, all the while.
    probes: list[dict[str, Any]] = []
    over = threading.Event()

    def probe() -> None:
        while not over.wait(args.local_every_s):
            started = time.monotonic()
            status, _ = cover.post(
                args.node,
                "/v1/chat/completions",
                {
                    "model": args.local_model,
                    "messages": [{"role": "user", "content": "Say the word: ready"}],
                    "max_tokens": 8,
                },
            )
            probes.append({"status": status, "seconds": round(time.monotonic() - started, 2)})

    if args.local_model:
        threading.Thread(target=probe, daemon=True).start()

    started = time.monotonic()
    here = nodes_of(args.node, headers)
    if args.add in here:
        raise SystemExit(f"the cell {args.add} is already in the tissue: start it --without it")
    before = ask(tasks)
    print("before", json.dumps(counts(before)), flush=True)

    adding = subprocess.Popen(
        [
            args.binary,
            "up",
            "--cells",
            args.cells_file,
            "--only",
            args.add,
            *shlex.split(args.up_args),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    joining = ask(extra)
    # From its door answering: starting an engine is not the tissue's time.
    up_after = wait_until(lambda: bool(get(f"{door_of[args.add]}/health", headers)), 600)
    joined = wait_until(lambda: args.add in nodes_of(args.node, headers), 60)
    added = ask(tasks)
    print("added", json.dumps(counts(added)), "joined after", joined, flush=True)

    # How long the tissue takes to count the cell out is watched from the moment it is told,
    # while the tasks are asked: taken after them, it was the time of the tasks (23.85).
    watched: dict[str, float | None] = {}

    def watch() -> None:
        watched["gone"] = wait_until(lambda: args.leave not in nodes_of(args.node, headers), 60)

    watcher = threading.Thread(target=watch, daemon=True)
    told = cover.post(door_of[args.leave], "/v1/leave", {})
    watcher.start()
    going = ask(extra)
    watcher.join(70)
    gone_after = watched.get("gone")
    removed = ask(tasks)
    print("removed", json.dumps(counts(removed)), "gone after", gone_after, flush=True)
    over.set()

    answered = [probe for probe in probes if probe["status"] == cover.OK]
    times = sorted(probe["seconds"] for probe in answered)
    found: dict[str, Any] = {
        "_generated_by": "python scripts/measure-join-leave.py",
        "bank": Path(args.bank).name,
        "seed": args.seed,
        "added_cell": args.add,
        "removed_cell": args.leave,
        "tasks": len(tasks),
        "seconds": round(time.monotonic() - started, 1),
        "criterion": CRITERION,
        "phases": {
            "before": counts(before),
            "while_joining": counts(joining),
            "added": counts(added),
            "while_going": counts(going),
            "removed": counts(removed),
        },
        "addition": flips(before, added),
        "removal": flips(before, removed),
        "engine_up_after_s": up_after,
        "joined_after_s": joined,
        "told_to_leave": told[0],
        "gone_after_s": gone_after,
        "asked_of_the_added_cell": sum(args.add in (row.get("proposed_by") or []) for row in added),
        "asked_of_the_removed_cell_afterwards": [
            row["task"] for row in removed if args.leave in (row.get("proposed_by") or [])
        ],
        "local": {
            "probes": len(probes),
            "unanswered": len(probes) - len(answered),
            "median_s": times[len(times) // 2] if times else None,
            "slowest_s": times[-1] if times else None,
        },
        "cells_at_the_end": sorted(nodes_of(args.node, headers)),
    }
    rows = {
        "before": before,
        "while_joining": joining,
        "added": added,
        "while_going": going,
        "removed": removed,
    }
    found["pictures"] = pictures_put_first(rows)
    found["verdict"] = judge(found)
    found["passes"] = all(found["verdict"].values())
    found["rows"] = rows
    Path(args.out).write_text(json.dumps(found, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({key: found[key] for key in ("verdict", "passes", "local")}, indent=1))
    adding.poll()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
