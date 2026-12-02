#!/usr/bin/env python3
"""Ask every kind of work of every cell alone and of the tissue, through one door.

Report section 23.3. The tissue is different cells, each unable to do whole kinds of work. This
asks the same tasks —reasoning in text, tracing code, reading a picture, cutting a shape out of
a picture, the meaning of a sentence as a vector, facts only the tissue learnt— of each cell by
the name of its model and of the tissue as `hecate`, all through the standard chat door of one
node, and writes who got what right, kind by kind.

    python scripts/measure-coverage.py --node http://127.0.0.1:8080 \\
        --cells llama-3.2-3b-instruct,qwen2.5-3b-instruct,… --remote deepseek-flash,… \\
        --bank examples/bank-verifiable-test-10.json --facts work/cell-a.json work/cell-b.json \\
        --teach examples/bank-verifiable.json --out coverage.json --cases coverage-cases.md

A cell that cannot take a task refuses it; a refusal is a wrong answer of that cell. Nothing is
started: the cells are already running (`hecate-node up --cells`).
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TISSUE = "hecate"
OK = 200
TIMEOUT_S = 900
AT_ONCE = 6
KINDS = (
    "reasoning",
    "code",
    "picture",
    "mask",
    "vector",
    "learnt",
    "action",
    "joint",
    "joint-fact",
    "joint-told",
)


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


# The token of the tissue, when its nodes ask for one (`--token` or HECATE_TOKEN). Two machines
# on a network are started with one; without this every request of a run came back 401.
TOKEN: list[str] = []


def headers() -> dict[str, str]:
    carried = {"Content-Type": "application/json"}
    if TOKEN:
        carried["Authorization"] = f"Bearer {TOKEN[0]}"
    return carried


def post(node: str, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(
        f"{node.rstrip('/')}{path}",
        data=json.dumps(body).encode("utf-8"),
        headers=headers(),
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read() or b"{}")
        except json.JSONDecodeError:
            return error.code, {}
    except (urllib.error.URLError, TimeoutError) as error:
        return 0, {"error": str(error)[:200]}


def said(reply: dict[str, Any]) -> str:
    """The text of a chat reply."""
    choices = reply.get("choices") or [{}]
    return str((choices[0].get("message") or {}).get("content") or "")


def detail(reply: dict[str, Any]) -> dict[str, Any]:
    found = reply.get("hecate")
    return found if isinstance(found, dict) else {}


def how(reply: dict[str, Any]) -> dict[str, Any]:
    """What the tissue did with a task: how it arrived, who proposed, whose answer came back."""
    about = detail(reply)
    tissue = about.get("tissue") if isinstance(about.get("tissue"), dict) else {}
    return {
        "served_by": about.get("served_by"),
        "composition": tissue.get("composition"),
        "niche": tissue.get("niche"),
        "niche_by": tissue.get("niche_by"),
        "proposed": [
            [cell.get("model"), cell.get("group")] for cell in tissue.get("proposers") or []
        ],
        "generations": tissue.get("generations"),
        # Whether the cell asked alone doubted what it wrote: what could be recovered by asking
        # another is counted from these, against what each cell answers alone (report 23.87).
        "doubted": tissue.get("doubted"),
        # The cells that proposed and were no voice, where the tissue was told that a cell
        # established weak is none (report 23.91): the tasks that option is judged on.
        "voiceless": tissue.get("voiceless"),
        # What one cell held and handed to the others, where the tissue did that.
        "relay": tissue.get("relay"),
        # The node of each cell that proposed, in the same order: two machines can serve one
        # model, and which machine answered is what a run with a second machine is about.
        "proposed_by": [cell.get("node") for cell in tissue.get("proposers") or []],
        # What each cell that proposed said of itself: how sure, how long, from the reserve.
        "proposed_how": [
            [
                cell.get("model"),
                cell.get("confidence"),
                cell.get("tokens"),
                cell.get("from_reserve"),
            ]
            for cell in tissue.get("proposers") or []
        ],
        # How each distinct answer ended, in the order of the groups: judged below, it says
        # whether a right answer was in hand when the cells disagreed.
        "answer_ends": tissue.get("answer_ends"),
        # The cells that looked again: whether each kept its answer, and how the second ended.
        "looked_again": [
            [cell.get("model"), cell.get("group"), cell.get("kept"), cell.get("end")]
            for cell in tissue.get("looked_again") or []
        ],
        # How each began, which is the whole of a short one.
        "answers": tissue.get("answers"),
        # What came of a program, where one was asked for: who wrote it, what it printed,
        # which answer that is, or why nothing came of it.
        "computed": tissue.get("computed"),
    }


def in_hand(task: dict[str, Any], reply: dict[str, Any]) -> dict[str, Any]:
    """Whether each distinct answer the cells gave was right, for a task that can judge a text.

    It is what says how often a right answer was in hand when the cells disagreed and the
    tissue took another: the room there is for choosing better.
    """
    judged = task.get("right_text")
    told = how(reply)
    ends = told.get("answer_ends") or told.get("answers")
    if judged is None or not isinstance(ends, list):
        return {}
    again = [look[3] for look in told.get("looked_again") or []]
    return {
        "ends_right": [bool(judged(end)) if isinstance(end, str) else None for end in ends],
        "second_right": [bool(judged(end)) if isinstance(end, str) else None for end in again],
    }


def tasks_of(args: argparse.Namespace) -> list[dict[str, Any]]:  # noqa: PLR0912, PLR0915
    """Every task of the test, each with its kind and what is needed to ask and judge it."""
    cells = _load("measure-cells.py")
    tissue = _load("measure-tissue.py")
    judge = _load("build-verifiable-bank.py").judge
    tasks: list[dict[str, Any]] = []
    bank = json.loads(Path(args.bank).read_text("utf-8"))["tareas"]
    taken: dict[str, int] = {}
    for task in bank:
        family = task["categoria"]
        if taken.get(family, 0) >= args.per_family:
            continue
        taken[family] = taken.get(family, 0) + 1
        prompt = task["prompt"].removesuffix(tissue.DIRECT_SUFFIX) + tissue.STEPS_SUFFIX
        tasks.append(
            {
                "kind": "code" if family == "code_trace" else "reasoning",
                "id": task["id"],
                "question": prompt,
                "expected": str(task["referencia"]),
                "body": {
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": tissue.CEILING,
                },
                "right": lambda reply, task=task: judge(task, tissue._conclusion(said(reply))),  # noqa: SLF001
                # The same judgement on a text that is not the reply: the end of an answer.
                "right_text": lambda text, task=task: judge(task, tissue._conclusion(text)),  # noqa: SLF001
            }
        )
    for path in args.facts:
        for index, fact in enumerate(json.loads(Path(path).read_text("utf-8"))):
            if index % args.facts_taught_every == 0:
                continue
            tasks.append(
                {
                    "kind": "learnt",
                    "id": fact["id"],
                    "question": fact["question"],
                    "expected": fact["answer"],
                    "body": {
                        "messages": [{"role": "user", "content": fact["question"]}],
                        "max_tokens": 64,
                    },
                    "right": lambda reply, fact=fact: (
                        fact["answer"]
                        in said(reply).replace(",", "").replace(".", "").replace(" ", "")
                    ),
                }
            )
    for index, task in enumerate(cells.visual_tasks(args.seed, args.pictures_per_family)):
        url = "data:image/png;base64," + base64.b64encode(task["picture"]).decode()
        content = [
            {"type": "text", "text": task["question"]},
            {"type": "image_url", "image_url": {"url": url}},
        ]
        tasks.append(
            {
                "kind": "picture",
                "id": f"picture-{task['family']}-{index:02d}",
                "question": task["question"],
                "expected": task["answer"][0],
                "body": {"messages": [{"role": "user", "content": content}], "max_tokens": 24},
                "right": lambda reply, task=task: cells.says(
                    said(reply), task["answer"], task["others"]
                ),
            }
        )
    for index, rectangle in enumerate(cells.rectangles(args.seed, args.masks)):
        image = cells.picture(rectangle)
        expected = [1 if pixel == cells.FIGURE else 0 for row in image for pixel in row]
        centre = (
            round((rectangle["x"] + rectangle["width"] / 2) / cells.SIDE, 4),
            round((rectangle["y"] + rectangle["height"] / 2) / cells.SIDE, 4),
        )
        url = "data:image/png;base64," + base64.b64encode(cells.png(image)).decode()
        content = [
            {"type": "text", "text": f"{centre[0]}, {centre[1]}"},
            {"type": "image_url", "image_url": {"url": url}},
        ]

        def mask_is_right(reply: dict[str, Any], expected: list[int] = expected) -> bool:
            output = detail(reply).get("output")
            mask = output.get("mask") if isinstance(output, dict) else None
            got = cells.unrolled(mask) if isinstance(mask, list) else []
            if len(got) != len(expected):
                return False
            differing = sum(a != b for a, b in zip(got, expected, strict=True))
            return differing <= 0.01 * sum(expected)

        tasks.append(
            {
                "kind": "mask",
                "id": f"mask-{index:02d}",
                "question": f"the shape at {centre[0]}, {centre[1]} of a generated picture",
                "expected": "the mask of the rectangle",
                "body": {
                    "modalities": ["mask"],
                    "messages": [{"role": "user", "content": content}],
                },
                "right": mask_is_right,
            }
        )
    for index, task in enumerate(cells.action_tasks(args.seed, args.actions)):
        content: Any = task["question"]
        if task["picture"] is not None:
            url = "data:image/png;base64," + base64.b64encode(task["picture"]).decode()
            content = [
                {"type": "text", "text": task["question"]},
                {"type": "image_url", "image_url": {"url": url}},
            ]

        def move_is_right(reply: dict[str, Any], answer: tuple[int, int] = task["answer"]) -> bool:
            # A cell that acts says the move as an action; one that writes ends on it.
            output = detail(reply).get("output")
            action = output.get("action") if isinstance(output, dict) else None
            if isinstance(action, list) and len(action) >= 2:
                # Whole numbers only: a move of 2.4 squares is not the move of 2.
                try:
                    moved = [float(part) for part in action[:2]]
                except (TypeError, ValueError):
                    return False
                if not all(part.is_integer() for part in moved):
                    return False
                return (int(moved[0]), int(moved[1])) == answer
            return cells.moves(said(reply)) == answer

        tasks.append(
            {
                "kind": "action",
                "id": f"action-{task['family']}-{index:03d}",
                "question": task["question"],
                "expected": f"{task['answer'][0]}, {task['answer'][1]}",
                "body": {"messages": [{"role": "user", "content": content}], "max_tokens": 160},
                "right": move_is_right,
            }
        )
    known = [
        fact
        for path in args.facts
        for index, fact in enumerate(json.loads(Path(path).read_text("utf-8")))
        if index % args.facts_taught_every != 0
    ]
    for index, task in enumerate(cells.joint_tasks(args.seed, args.joint, known)):
        # The task, and its control with what had to be read or known written in it.
        for kind, words, picture in (
            (
                "joint" if task["picture"] is not None else "joint-fact",
                task["question"],
                task["picture"],
            ),
            ("joint-told", task["told"], None),
        ):
            prompt = words + tissue.STEPS_SUFFIX
            content = prompt
            if picture is not None:
                url = "data:image/png;base64," + base64.b64encode(picture).decode()
                content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": url}},
                ]
            number = {"answer_type": "number", "answer": task["answer"]}
            tasks.append(
                {
                    "kind": kind,
                    "id": f"{kind}-{task['family']}-{index:03d}",
                    "question": prompt,
                    "expected": str(task["answer"]),
                    "body": {
                        "messages": [{"role": "user", "content": content}],
                        "max_tokens": tissue.CEILING,
                    },
                    "right": lambda reply, number=number: judge(
                        number,
                        tissue._conclusion(said(reply)),  # noqa: SLF001
                    ),
                    "right_text": lambda text, number=number: judge(
                        number,
                        tissue._conclusion(text),  # noqa: SLF001
                    ),
                }
            )
    made = cells.triples(args.seed, args.vectors) if args.vectors else list(cells.TRIPLES)
    for index, triple in enumerate(made):
        tasks.append(
            {
                "kind": "vector",
                "id": f"vector-{index:02d}",
                "question": f"is «{triple[1]}» nearer to «{triple[0]}» than «{triple[2]}» is",
                "expected": "the paraphrase is nearer",
                "triple": triple,
            }
        )
    return tasks


def ask_task(node: str, model: str, task: dict[str, Any]) -> dict[str, Any]:
    """One task asked of one model (or of the tissue): whether it was right, and how."""
    started = time.monotonic()
    if task["kind"] == "vector":
        cells = _load("measure-cells.py")
        vectors = []
        status = OK
        reply: dict[str, Any] = {}
        for sentence in task["triple"]:
            status, reply = post(
                node,
                "/v1/chat/completions",
                {
                    "model": model,
                    "modalities": ["vector"],
                    "messages": [{"role": "user", "content": sentence}],
                },
            )
            output = detail(reply).get("output")
            vector = output.get("vector") if isinstance(output, dict) else None
            if status != OK or not isinstance(vector, list):
                vectors = []
                break
            vectors.append(vector)
        right = len(vectors) == len(task["triple"]) and cells.cosine(
            vectors[0], vectors[1]
        ) > cells.cosine(vectors[0], vectors[2])
        text = "vectors returned" if vectors else ""
    else:
        status, reply = post(node, "/v1/chat/completions", {"model": model} | task["body"])
        right = status == OK and bool(task["right"](reply))
        text = said(reply)
    return {
        "kind": task["kind"],
        "task": task["id"],
        "arm": model,
        "status": status,
        "right": bool(right),
        "answer": " ".join(text.split())[:300],
        "seconds": round(time.monotonic() - started, 2),
    } | (how(reply) | in_hand(task, reply) if model == TISSUE else {})


def taught_tasks(bank: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    """The development tasks a tissue is taught with.

    The first `--teach-tasks` of the bank, as it always was, is the first three families and
    a little of the fourth: a tissue taught so has never been checked on the other four and
    is then asked all eight. With `--teach-per-family` it is that many of every family.
    """
    if not args.teach_per_family:
        return bank[: args.teach_tasks]
    taken: dict[str, int] = {}
    tasks = []
    for task in bank:
        family = task["categoria"]
        if taken.get(family, 0) < args.teach_per_family:
            taken[family] = taken.get(family, 0) + 1
            tasks.append(task)
    return tasks


def teach(args: argparse.Namespace) -> dict[str, int]:
    """What a tissue that has been running would know: development tasks, with their answers."""
    cells = _load("measure-cells.py")
    tissue = _load("measure-tissue.py")
    taught = {"text": 0, "learnt": 0, "picture": 0}
    for task in taught_tasks(json.loads(Path(args.teach).read_text("utf-8"))["tareas"], args):
        prompt = task["prompt"].removesuffix(tissue.DIRECT_SUFFIX) + tissue.STEPS_SUFFIX
        body = {
            "prompt": prompt,
            "max_tokens": tissue.CEILING,
            "referencia": str(task["referencia"]),
        }
        taught["text"] += post(args.node, "/v1/completions", body)[0] == OK
    for path in args.facts:
        for index, fact in enumerate(json.loads(Path(path).read_text("utf-8"))):
            if index % args.facts_taught_every == 0:
                body = {"prompt": fact["question"], "max_tokens": 64, "referencia": fact["answer"]}
                taught["learnt"] += post(args.node, "/v1/completions", body)[0] == OK
    for task in cells.visual_tasks(args.teach_seed, args.teach_pictures):
        # With the token of the tissue, when it asks for one: sent without it, every picture
        # of the teaching was refused and a tissue was "taught" no picture (report 23.85).
        taught["picture"] += cells.teach(args.node, TOKEN[0] if TOKEN else "", task) == OK
    return taught


def table(rows: list[dict[str, Any]], arms: list[str]) -> dict[str, dict[str, dict[str, int]]]:
    """Right answers of every arm in every kind of work."""
    out: dict[str, dict[str, dict[str, int]]] = {arm: {} for arm in arms}
    for row in rows:
        cell = out[row["arm"]].setdefault(row["kind"], {"right": 0, "of": 0})
        cell["of"] += 1
        cell["right"] += int(row["right"])
    return out


def doubts(rows: list[dict[str, Any]], cells: list[str]) -> dict[str, dict[str, int]]:
    """What the answers the tissue gave marked as doubted were worth, kind by kind.

    The cell asked alone doubted what it wrote and the answer went back marked so (report
    23.87). Every cell was also asked alone, so what asking another would have had is known:
    an answer is `recoverable` when the tissue was wrong and some cell alone was right.
    """
    by_task: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        by_task.setdefault(row["task"], {})[row["arm"]] = row
    out: dict[str, dict[str, int]] = {}
    for arms in by_task.values():
        ours = arms.get(TISSUE)
        if ours is None or not ours.get("doubted"):
            continue
        some_cell = any(arms[cell]["right"] for cell in cells if cell in arms)
        for key in (ours["kind"], "every kind"):
            found = out.setdefault(
                key, {"doubted": 0, "right": 0, "recoverable": 0, "no_cell_had_it": 0}
            )
            found["doubted"] += 1
            found["right"] += int(ours["right"])
            found["recoverable"] += int(not ours["right"] and some_cell)
            found["no_cell_had_it"] += int(not ours["right"] and not some_cell)
    return out


def beyond(rows: list[dict[str, Any]], remote: list[str]) -> dict[str, dict[str, Any]]:
    """How often the tissue went to a cell beyond the network, and what a task then took.

    Kind by kind, over what the tissue said it did with each task: whether the first cell
    that proposed is one beyond the network, whether one was asked at all, whether the answer
    that came back is one's, and the seconds and generations of a task with and without.
    A tissue that orders its cells by what was checked of them may put the far cell first
    wherever it is shown better (report 23.83): this is where that is seen and what it costs.
    """
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row["arm"] != TISSUE:
            continue
        models = [cell[0] for cell in row.get("proposed") or []]
        nodes = row.get("proposed_by") or []
        answered = {
            model
            for model, node in zip(models, nodes, strict=False)
            if node == row.get("served_by")
        }
        first = bool(models) and models[0] in remote
        for key in (row["kind"], "every kind"):
            found = out.setdefault(
                key,
                {
                    "tasks": 0,
                    "first_is_beyond": 0,
                    "right_when_first_is_beyond": 0,
                    "one_beyond_was_asked": 0,
                    "answer_is_of_one_beyond": 0,
                    "seconds_when_first_is_beyond": 0.0,
                    "seconds_otherwise": 0.0,
                    "generations": 0,
                },
            )
            found["tasks"] += 1
            found["first_is_beyond"] += int(first)
            found["right_when_first_is_beyond"] += int(first and bool(row["right"]))
            found["one_beyond_was_asked"] += int(any(model in remote for model in models))
            found["answer_is_of_one_beyond"] += int(any(model in remote for model in answered))
            took = "seconds_when_first_is_beyond" if first else "seconds_otherwise"
            found[took] += float(row.get("seconds") or 0.0)
            found["generations"] += int(row.get("generations") or 0)
    for found in out.values():
        for took in ("seconds_when_first_is_beyond", "seconds_otherwise"):
            found[took] = round(found[took], 2)
    return out


def summary(rows: list[dict[str, Any]], cells: list[str], remote: list[str]) -> dict[str, Any]:
    """The table, the best cell of each kind, and the tissue against it, task by task."""
    sign = _load("measure-tissue.py")._sign_test  # noqa: SLF001
    arms = [*cells, TISSUE]
    counted = table(rows, arms)
    by: dict[tuple[str, str], dict[str, bool]] = {}
    for row in rows:
        by.setdefault((row["arm"], row["kind"]), {})[row["task"]] = row["right"]
    kinds = [kind for kind in KINDS if any(kind in counted[arm] for arm in arms)]
    per_kind = {}
    for kind in kinds:
        best = max(cells, key=lambda cell: counted[cell].get(kind, {}).get("right", 0))
        ours, theirs = by.get((TISSUE, kind), {}), by.get((best, kind), {})
        shared = sorted(ours.keys() & theirs.keys())
        only_tissue = sum(ours[t] and not theirs[t] for t in shared)
        only_cell = sum(theirs[t] and not ours[t] for t in shared)
        best_right = counted[best].get(kind, {}).get("right", 0)
        tissue_right = counted[TISSUE].get(kind, {}).get("right", 0)
        p = sign(only_tissue, only_cell)
        below = p < 0.05 and only_cell > only_tissue
        per_kind[kind] = {
            "tasks": len(shared),
            "best_cell": best,
            "best_cell_is_remote": best in remote,
            "best_cell_right": best_right,
            "tissue_right": tissue_right,
            "only_the_tissue": only_tissue,
            "only_the_best_cell": only_cell,
            "p_sign_test": round(p, 4),
            "the_tissue_is": "below" if below else ("above" if p < 0.05 else "not told apart"),
            "a_hole": tissue_right < 0.8 * best_right or below,
            "cells_with_a_hole_here": [
                cell
                for cell in cells
                if counted[cell].get(kind, {}).get("right", 0)
                <= 0.1 * counted[cell].get(kind, {}).get("of", 1)
            ],
        }
    overall = {
        arm: round(
            sum(
                counted[arm].get(kind, {}).get("right", 0)
                / max(1, counted[arm].get(kind, {}).get("of", 1))
                for kind in kinds
            )
            / max(1, len(kinds)),
            4,
        )
        for arm in arms
    }
    return {
        "kinds": kinds,
        "remote_cells": remote,
        "table": counted,
        "per_kind": per_kind,
        "share_right_over_the_kinds_counted_alike": overall,
        "cells_without_a_hole": [
            cell
            for cell in cells
            if not any(cell in per_kind[k]["cells_with_a_hole_here"] for k in kinds)
        ],
        "kinds_where_the_tissue_has_a_hole": [kind for kind in kinds if per_kind[kind]["a_hole"]],
        "answers_marked_as_doubted": doubts(rows, cells),
        "asked_beyond_the_network": beyond(rows, remote),
    }


def _inside(ours: dict[str, Any]) -> str:
    """What the tissue did with a task it lost, in one line."""
    did = f"{ours.get('composition')}, proposed by {ours.get('proposed')}"
    return f"- **Inside the tissue:** {did}, answer of `{ours.get('served_by')}`"


def cases(rows: list[dict[str, Any]], tasks: list[dict[str, Any]], cells: list[str]) -> str:
    """Every task the tissue lost that some cell had, kind by kind, with what was answered."""
    about = {task["id"]: task for task in tasks}
    by_task: dict[str, dict[str, dict[str, Any]]] = {}
    for row in rows:
        by_task.setdefault(row["task"], {})[row["arm"]] = row
    out = ["# The tasks the tissue lost that a cell alone had", ""]
    for kind in KINDS:
        lost = [
            (task, arms)
            for task, arms in sorted(by_task.items())
            if about[task]["kind"] == kind
            and TISSUE in arms
            and not arms[TISSUE]["right"]
            and any(arms[c]["right"] for c in cells if c in arms)
        ]
        if not lost:
            continue
        out += [f"## {kind}: {len(lost)}", ""]
        for task, arms in lost:
            ours = arms[TISSUE]
            had = ", ".join(f"`{c}`" for c in cells if c in arms and arms[c]["right"])
            out += [
                f"### `{task}`",
                "",
                f"- **Asked:** {' '.join(str(about[task]['question']).split())[:300]}",
                f"- **Expected:** `{about[task]['expected']}`",
                f"- **Cells that had it alone:** {had}",
                _inside(ours),
                f"- **The tissue answered:** {ours['answer']}",
                "",
            ]
    return "\n".join(out) + "\n"


def self_test() -> int:
    """The counting, on rows written by hand."""
    rows = []
    for task, (a, b, t) in {
        "r1": (1, 0, 1),
        "r2": (1, 0, 1),
        "p1": (0, 1, 1),
        "p2": (0, 1, 0),
    }.items():
        kind = "reasoning" if task.startswith("r") else "picture"
        for arm, right in (("a", a), ("b", b), (TISSUE, t)):
            rows.append({"kind": kind, "task": task, "arm": arm, "right": bool(right)})
    found = summary(rows, ["a", "b"], ["b"])
    assert found["table"]["a"] == {
        "reasoning": {"right": 2, "of": 2},
        "picture": {"right": 0, "of": 2},
    }
    assert found["per_kind"]["picture"]["best_cell"] == "b"
    assert found["per_kind"]["picture"]["best_cell_is_remote"]
    assert found["per_kind"]["picture"]["cells_with_a_hole_here"] == ["a"]
    assert found["cells_without_a_hole"] == []
    assert found["kinds_where_the_tissue_has_a_hole"] == ["picture"], found["per_kind"]["picture"]
    assert found["share_right_over_the_kinds_counted_alike"] == {"a": 0.5, "b": 0.5, TISSUE: 0.75}
    assert found["answers_marked_as_doubted"] == {}, "no answer was marked"
    # Three answers marked as doubted: one right, one wrong that `b` had, one nobody had.
    for row in rows:
        if row["arm"] == TISSUE and row["task"] in ("r1", "p2"):
            row["doubted"] = True
    rows += [
        {"kind": "picture", "task": "p3", "arm": arm, "right": False} | extra
        for arm, extra in (("a", {}), ("b", {}), (TISSUE, {"doubted": True}))
    ]
    marked = doubts(rows, ["a", "b"])
    assert marked["every kind"] == {
        "doubted": 3,
        "right": 1,
        "recoverable": 1,
        "no_cell_had_it": 1,
    }, marked
    assert marked["picture"]["recoverable"] == 1
    assert marked["reasoning"] == {"doubted": 1, "right": 1, "recoverable": 0, "no_cell_had_it": 0}
    # Two tasks of the tissue: `b`, beyond the network, first and right in one; `a` alone in
    # the other, its answer the one that came back.
    far = beyond(
        [
            {
                "kind": "code",
                "task": "c1",
                "arm": TISSUE,
                "right": True,
                "seconds": 2.5,
                "generations": 2,
                "proposed": [["b", 0], ["a", 0]],
                "proposed_by": ["n2", "n1"],
                "served_by": "n2",
            },
            {
                "kind": "code",
                "task": "c2",
                "arm": TISSUE,
                "right": False,
                "seconds": 1.0,
                "generations": 1,
                "proposed": [["a", 0]],
                "proposed_by": ["n1"],
                "served_by": "n1",
            },
            {"kind": "code", "task": "c1", "arm": "b", "right": True, "seconds": 9.0},
        ],
        ["b"],
    )
    assert (
        far["code"]
        == far["every kind"]
        == {
            "tasks": 2,
            "first_is_beyond": 1,
            "right_when_first_is_beyond": 1,
            "one_beyond_was_asked": 1,
            "answer_is_of_one_beyond": 1,
            "seconds_when_first_is_beyond": 2.5,
            "seconds_otherwise": 1.0,
            "generations": 3,
        }
    ), far
    print("self-test: ok")
    return 0


def again(args: argparse.Namespace, tasks: list[dict[str, Any]]) -> int:
    """One cell alone asked each task several times, one after another.

    How its answers would be put together is not decided here: each draw is kept, and the
    counts that bound any way of doing it are given (right on the first, on more than half,
    on any).
    """
    model, _, times = args.again.rpartition(":")
    if not model or not times.isdigit() or int(times) < 1:
        raise SystemExit("--again takes MODEL:TIMES with TIMES one or more")
    draws = int(times)
    rows: list[dict[str, Any]] = []
    started = time.monotonic()

    def one(task: dict[str, Any]) -> list[dict[str, Any]]:
        return [ask_task(args.node, model, task) for _ in range(draws)]

    # `--tasks-at-once` tasks at a time, as the tissue was asked; the draws of one task one
    # after another.
    with ThreadPoolExecutor(max(1, args.tasks_at_once)) as several:
        every = list(several.map(one, tasks))
    for position, (task, asked) in enumerate(zip(tasks, every, strict=True), 1):
        right = [row["right"] for row in asked]
        rows.append(
            {
                "kind": task["kind"],
                "task": task["id"],
                "arm": model,
                "draws_right": right,
                "answers": [row["answer"] for row in asked],
                "seconds": round(sum(row["seconds"] for row in asked), 2),
            }
        )
        if position % 20 == 0 or position == len(tasks):
            print(f"{position}/{len(tasks)} tasks, {time.monotonic() - started:.0f} s", flush=True)
    counts = {
        "tasks": len(rows),
        "draws_a_task": draws,
        "right_on_the_first": sum(row["draws_right"][0] for row in rows),
        "right_on_more_than_half": sum(2 * sum(row["draws_right"]) > draws for row in rows),
        "right_on_any": sum(any(row["draws_right"]) for row in rows),
        "right_by_draw": [sum(row["draws_right"][i] for row in rows) for i in range(draws)],
    }
    result = {
        "_generated_by": "python scripts/measure-coverage.py --again",
        "bank": Path(args.bank).name,
        "model": model,
        "seconds": round(time.monotonic() - started, 1),
        "counts": counts,
        "rows": rows,
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(counts, indent=1))
    return 0


def ask_all(
    args: argparse.Namespace, tasks: list[dict[str, Any]], arms: list[str]
) -> list[dict[str, Any]]:
    """Every task asked of every arm, `--tasks-at-once` tasks at a time, in the bank's order."""
    rows: list[dict[str, Any]] = []
    started = time.monotonic()

    def one(task: dict[str, Any]) -> list[dict[str, Any]]:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            return list(pool.map(lambda arm: ask_task(args.node, arm, task), arms))

    with ThreadPoolExecutor(max(1, args.tasks_at_once)) as several:
        for position, got in enumerate(several.map(one, tasks), 1):
            rows.extend(got)
            if position % 20 == 0 or position == len(tasks):
                print(
                    f"{position}/{len(tasks)} tasks, {time.monotonic() - started:.0f} s",
                    flush=True,
                )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--node", help="the door: any node of the tissue")
    parser.add_argument("--cells", default="", help="the models of the cells, by commas")
    parser.add_argument("--remote", default="", help="of those, the ones reached over a network")
    parser.add_argument("--bank", default=str(ROOT / "examples" / "bank-verifiable-test-10.json"))
    parser.add_argument("--per-family", type=int, default=20)
    parser.add_argument("--facts", nargs="*", default=[])
    parser.add_argument("--facts-taught-every", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--pictures-per-family", type=int, default=12)
    parser.add_argument("--masks", type=int, default=12)
    parser.add_argument(
        "--actions",
        type=int,
        default=0,
        help="made actions with their answer computed: half told in words, half shown (0: none)",
    )
    parser.add_argument(
        "--joint",
        type=int,
        default=0,
        help="made tasks that need two cells at once (a picture or a learnt fact, then an "
        "arithmetic), each with its control told in words (0: none)",
    )
    parser.add_argument(
        "--vectors",
        type=int,
        default=0,
        help="triples of sentences made from the seed (0: the six written by hand)",
    )
    parser.add_argument("--teach", help="a development bank the tissue is taught with first")
    parser.add_argument("--teach-tasks", type=int, default=80)
    parser.add_argument(
        "--teach-per-family",
        type=int,
        default=0,
        help="teach this many tasks of every family of the bank, not its first --teach-tasks",
    )
    parser.add_argument("--teach-seed", type=int, default=20261119)
    parser.add_argument("--teach-pictures", type=int, default=6)
    parser.add_argument("--only", default="", help="kinds of work to ask, by commas (all if empty)")
    parser.add_argument(
        "--tissue-only",
        action="store_true",
        help="ask only the tissue: for the same tissue with and without one of its cells",
    )
    parser.add_argument(
        "--token", default="", help="the token of the tissue, if its nodes ask for one"
    )
    parser.add_argument(
        "--again",
        default="",
        help="MODEL:TIMES, the control of one cell asked as many times as the tissue spends "
        "generations: that model alone is asked each task TIMES times and nothing else is",
    )
    parser.add_argument(
        "--tasks-at-once",
        type=int,
        default=1,
        help="how many tasks are being asked at a time (1: one after another, as every run "
        "before 2026-11-29 was)",
    )
    parser.add_argument("--out", default="coverage.json")
    parser.add_argument("--cases")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.token or os.environ.get("HECATE_TOKEN"):
        TOKEN.append(args.token or os.environ["HECATE_TOKEN"])
    cells = [name for name in args.cells.split(",") if name]
    remote = [name for name in args.remote.split(",") if name]
    only = {kind for kind in args.only.split(",") if kind}
    tasks = [task for task in tasks_of(args) if not only or task["kind"] in only]
    taught = teach(args) if args.teach else {}
    print("taught", taught, flush=True)
    started = time.monotonic()
    if args.again:
        return again(args, tasks)
    arms = [TISSUE] if args.tissue_only else [*cells, TISSUE]
    rows = ask_all(args, tasks, arms)
    result = {
        "_generated_by": "python scripts/measure-coverage.py",
        "bank": Path(args.bank).name,
        "seed": args.seed,
        "tasks": len(tasks),
        "taught": taught,
        "seconds": round(time.monotonic() - started, 1),
        "tasks_at_once": max(1, args.tasks_at_once),
        **(
            {"cells_of_the_tissue": cells, "table": table(rows, [TISSUE])}
            if args.tissue_only
            else summary(rows, cells, remote)
        ),
        "rows": rows,
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    if args.tissue_only:
        print(json.dumps(result["table"], indent=1))
        return 0
    if args.cases:
        Path(args.cases).write_text(cases(rows, tasks, cells), "utf-8")
    shown = (
        "table",
        "per_kind",
        "share_right_over_the_kinds_counted_alike",
        "kinds_where_the_tissue_has_a_hole",
    )
    print(json.dumps({key: result[key] for key in shown}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
