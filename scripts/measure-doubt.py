#!/usr/bin/env python3
"""Measure what a busy tissue gains by not leaving alone a cell that doubts its answer.

A busy tissue puts each question to one cell. This asks the same bank at several doors that
are already running —one that leaves the cell alone, one that asks another cell when the first
is less sure than it usually is, one that asks every cell every question— and at each cell by
itself, and counts what each got right and how many generations it paid.

    python scripts/measure-doubt.py \\
        --door alone=http://127.0.0.1:19011 --door doubt=http://127.0.0.1:19012 \\
        --door full=http://127.0.0.1:19013 \\
        --cells http://127.0.0.1:19010 --cell-names llama-3.2-3b,qwen2.5-3b \\
        --warm-up examples/bank-verifiable.json --bank examples/bank-verifiable-test-5.json

The questions are asked in an order drawn from `--order-seed`, not family by family: what is
low for a cell is read from its last answers, and a bank asked one family after another is a
drift no caller produces.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def _tissue() -> Any:
    """The helpers of `measure-tissue.py`: one way of asking and of judging, not two."""
    spec = importlib.util.spec_from_file_location(
        "_measure_tissue", ROOT / "scripts" / "measure-tissue.py"
    )
    if spec is None or spec.loader is None:
        raise SystemExit("scripts/measure-tissue.py cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _pairs(raw: list[str]) -> dict[str, str]:
    pairs = {}
    for item in raw:
        name, _, url = item.partition("=")
        if not name or not url:
            raise SystemExit(f"--door takes name=URL, not {item!r}")
        pairs[name] = url.rstrip("/")
    return pairs


def summary(rows: list[dict[str, Any]], arms: list[str], tasks: int) -> dict[str, Any]:
    """Hits, cost and doubts of each arm, and each door against the others, pair by pair."""
    by_arm = {arm: {row["task"]: row for row in rows if row["arm"] == arm} for arm in arms}
    out: dict[str, Any] = {"arms": {}, "pairs": {}}
    for arm, answered in by_arm.items():
        doubted = [row for row in answered.values() if row.get("doubted")]
        out["arms"][arm] = {
            "hits": sum(row["hit"] for row in answered.values()),
            "of": tasks,
            "generations": sum(row["generations"] for row in answered.values()),
            "doubted": len(doubted),
            "doubted_and_right_in_the_end": sum(row["hit"] for row in doubted),
        }
    return out | {"pairs": _against(by_arm)}


def _against(by_arm: dict[str, dict[str, dict[str, Any]]]) -> dict[str, Any]:
    sign = _tissue()._sign_test  # noqa: SLF001
    pairs = {}
    names = list(by_arm)
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            shared = by_arm[first].keys() & by_arm[second].keys()
            only_first = sum(
                by_arm[first][task]["hit"] and not by_arm[second][task]["hit"] for task in shared
            )
            only_second = sum(
                by_arm[second][task]["hit"] and not by_arm[first][task]["hit"] for task in shared
            )
            pairs[f"{first} / {second}"] = {
                "only_the_first": only_first,
                "only_the_second": only_second,
                "p_sign_test": round(sign(only_first, only_second), 4),
            }
    return pairs


def self_test() -> int:
    """The counting, on rows written by hand."""
    rows = [
        {"task": "a", "arm": "alone", "hit": False, "generations": 1, "doubted": False},
        {"task": "b", "arm": "alone", "hit": True, "generations": 1, "doubted": False},
        {"task": "a", "arm": "doubt", "hit": True, "generations": 2, "doubted": True},
        {"task": "b", "arm": "doubt", "hit": True, "generations": 1, "doubted": False},
    ]
    got = summary(rows, ["alone", "doubt"], 2)
    assert got["arms"]["alone"] == {
        "hits": 1,
        "of": 2,
        "generations": 2,
        "doubted": 0,
        "doubted_and_right_in_the_end": 0,
    }, got
    assert got["arms"]["doubt"]["generations"] == 3, got
    assert got["arms"]["doubt"]["doubted_and_right_in_the_end"] == 1, got
    assert got["pairs"]["alone / doubt"] == {
        "only_the_first": 0,
        "only_the_second": 1,
        "p_sign_test": 1.0,
    }, got
    assert _pairs(["a=http://x/"]) == {"a": "http://x"}
    print("self-test: ok")
    return 0


def _warm_up(tissue: Any, doors: dict[str, str], args: argparse.Namespace, worked: Any) -> None:
    """What a tissue that has been running knows.

    Which cell has been right, from answers that were checked, and what each cell's confidence
    usually is.
    """
    post = tissue._post  # noqa: SLF001
    only = {name for name in args.warm_up_doors.split(",") if name}
    warmed = [url for name, url in doors.items() if not only or name in only]
    first = json.loads(Path(args.warm_up).read_text("utf-8"))["tareas"]
    random.Random(args.order_seed).shuffle(first)  # noqa: S311 - an order, not a secret
    for position, task in enumerate(first[: args.warm_up_tasks], 1):
        body = worked(task) | {"referencia": str(task["referencia"])}
        with ThreadPoolExecutor(len(warmed)) as pool:
            list(pool.map(partial(_put, post, body), warmed))
        if position % 20 == 0:
            print(f"warm-up {position}/{args.warm_up_tasks}", flush=True)


def _put(post: Any, body: dict[str, Any], url: str) -> Any:
    return post(f"{url}/v1/completions", body)


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--door", action="append", default=[], help="name=URL of a tissue door")
    parser.add_argument("--cells", help="URL of a node without --tissue that reaches every cell")
    parser.add_argument("--cell-names", default="", help="the models of the cells, by commas")
    parser.add_argument("--bank", default=str(ROOT / "examples" / "bank-verifiable-test-5.json"))
    parser.add_argument("--warm-up", help="a bank asked first at every door, with its answers")
    parser.add_argument("--warm-up-tasks", type=int, default=80)
    parser.add_argument(
        "--warm-up-doors",
        default="",
        help="the doors that get the warm-up, by commas; every door if empty",
    )
    parser.add_argument("--order-seed", type=int, default=1)
    parser.add_argument(
        "--cell-repeats", type=int, default=1, help="times each cell is asked alone"
    )
    parser.add_argument("--out", default="doubt.json")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = _arguments()
    if args.self_test:
        return self_test()

    tissue = _tissue()
    doors = _pairs(args.door)
    names = [name for name in args.cell_names.split(",") if name]
    tasks = json.loads(Path(args.bank).read_text("utf-8"))["tareas"]
    judge, judged_by = tissue._load_judge(tasks)  # noqa: SLF001
    order = random.Random(args.order_seed)  # noqa: S311 - an order, not a secret
    order.shuffle(tasks)

    def worked(task: dict[str, Any]) -> dict[str, Any]:
        prompt = task["prompt"].removesuffix(tissue.DIRECT_SUFFIX) + tissue.STEPS_SUFFIX
        return {"prompt": prompt, "max_tokens": tissue.CEILING}

    if args.warm_up:
        _warm_up(tissue, doors, args, worked)

    arms = [f"cell:{name}" for name in names] + [f"door:{name}" for name in doors]
    # A cell asked again: how much it differs from itself is the noise any difference is read
    # against.
    arms += [f"cell:{name}#{turn}" for turn in range(2, args.cell_repeats + 1) for name in names]

    def ask(arm: str, task: dict[str, Any]) -> dict[str, Any]:
        kind, _, which = arm.partition(":")
        body = worked(task)
        if kind == "cell":
            body["model_id"] = which.partition("#")[0]
            url = args.cells
        else:
            url = doors[which]
        asked_at = time.monotonic()
        status, reply = tissue._post(f"{url}/v1/completions", body)  # noqa: SLF001
        seconds = round(time.monotonic() - asked_at, 2)
        text = tissue._conclusion(str(reply.get("text") or ""))  # noqa: SLF001
        report = reply.get("tissue") or {}
        return {
            "task": task["id"],
            "category": task["categoria"],
            "arm": arm,
            "status": status,
            "hit": bool(status == 200 and judge(task, text)),
            "text": text,
            "confidence": reply.get("confianza"),
            "served_by": reply.get("served_by"),
            "composition": report.get("composition"),
            "doubted": bool(report.get("doubted")),
            "niche": report.get("niche"),
            "niche_by": report.get("niche_by"),
            "held_back": report.get("held_back"),
            "seconds": seconds,
            "voices": report.get("voices"),
            "answers": report.get("answers"),
            "proposed": [
                [cell.get("model"), cell.get("group")] for cell in report.get("proposers") or []
            ],
            "looked_again": [
                [cell.get("model"), cell.get("group")] for cell in report.get("looked_again") or []
            ],
            "generations": int(report.get("generations", 1 if status == 200 else 0)),
        }

    rows: list[dict[str, Any]] = []
    started = time.monotonic()
    for position, task in enumerate(tasks, 1):
        with ThreadPoolExecutor(len(arms)) as pool:
            rows.extend(pool.map(partial(ask, task=task), arms))
        if position % 20 == 0 or position == len(tasks):
            print(f"{position}/{len(tasks)} tasks, {time.monotonic() - started:.0f} s", flush=True)

    ledgers = {}
    for name, url in doors.items():
        status, text = tissue._get(f"{url}/health")  # noqa: SLF001
        if status == 200:
            health = json.loads(text)
            ledgers[name] = health.get("tissue", {}).get("composition", {}) | {
                "between_nodes": health.get("between_nodes")
            }
    result = {
        "_about": "a busy tissue that leaves a cell alone, one that does not when it doubts, "
        "and one that asks every cell",
        "_generated_by": "python scripts/measure-doubt.py",
        "bank": Path(args.bank).name,
        "tasks": len(tasks),
        "order_seed": args.order_seed,
        "warm_up": Path(args.warm_up).name if args.warm_up else None,
        "warm_up_tasks": args.warm_up_tasks if args.warm_up else 0,
        "warm_up_doors": args.warm_up_doors or "all",
        "judge": judged_by,
        "seconds": round(time.monotonic() - started, 1),
        **summary(rows, arms, len(tasks)),
        "doors": ledgers,
        "rows": rows,
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({key: result[key] for key in ("arms", "pairs")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
