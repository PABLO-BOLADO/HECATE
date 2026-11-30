#!/usr/bin/env python3
"""The first day of two machines (report, section 23.79), asked from one of them.

Two nodes are already running, each started with the same token and no seed. This asks what
the section predicts and writes what it saw; it starts and stops nothing on this machine. The
second machine's cell is stopped and started through `--stop` and `--start`, two commands
given by whoever runs it (for a board: `ssh user@board sudo systemctl stop hecate-cell`).

    python scripts/two-machines-first-day.py --here http://127.0.0.1:8080 \\
        --there http://board:8080 --there-model gemma-3-4b-it \\
        --stop "ssh user@board sudo systemctl stop hecate-cell" \\
        --start "ssh user@board sudo systemctl start hecate-cell" --out first-day.json

The token is read from HECATE_TOKEN and is never written. What is asked:

    found      each door lists a cell of the other machine, and after how many seconds
    refused    a request with another token is refused at both doors
    doors      the same questions of text, pictures and shapes at both doors
    own        the second machine's own model at its own door, idle and while the tissue works
    lost       a hundred questions; the second machine stopped at the 40th, started at the 70th
    reported   what each node says of what crossed between them
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import os
import ssl
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

OK = 200
TIMEOUT_S = 300
# Nodes that make their certificate from the token are not known to any authority: the
# token is what is trusted, and it travels in every request.
UNVERIFIED = ssl.create_default_context()
UNVERIFIED.check_hostname = False
UNVERIFIED.verify_mode = ssl.CERT_NONE


def _cells() -> Any:
    path = Path(__file__).resolve().parent / "measure-cells.py"
    spec = importlib.util.spec_from_file_location("measure_cells", path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def call(
    door: str, path: str, body: dict[str, Any] | None, token: str, timeout: float = TIMEOUT_S
) -> tuple[int, dict[str, Any], float]:
    """One request at a door: its status, its body and the seconds it took."""
    carried = {"Content-Type": "application/json"}
    if token:
        carried["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        f"{door.rstrip('/')}{path}",
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers=carried,
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=UNVERIFIED) as reply:
            return reply.status, json.loads(reply.read() or b"{}"), time.monotonic() - started
    except urllib.error.HTTPError as error:
        return error.code, {}, time.monotonic() - started
    except (urllib.error.URLError, OSError, ValueError) as error:
        return 0, {"error": str(error)}, time.monotonic() - started


def nodes_listed(door: str, token: str) -> set[str]:
    status, body, _ = call(door, "/v1/tissue/catalogue", None, token, 10)
    if status != OK:
        return set()
    return {str(cell.get("node")) for cell in body.get("cells", [])}


def found(args: argparse.Namespace, token: str) -> dict[str, Any]:
    """Whether each door lists a cell of a node the other door calls its own."""
    started = time.monotonic()
    seen: dict[str, Any] = {"within_s": args.find_within}
    while time.monotonic() - started < args.find_within:
        here, there = nodes_listed(args.here, token), nodes_listed(args.there, token)
        if len(here) > 1 and len(there) > 1 and here & there:
            seen |= {"seconds": round(time.monotonic() - started, 1), "holds": True}
            break
        time.sleep(2)
    else:
        seen["holds"] = False
    seen["here_lists"] = sorted(nodes_listed(args.here, token))
    seen["there_lists"] = sorted(nodes_listed(args.there, token))
    return seen


def refused(args: argparse.Namespace) -> dict[str, Any]:
    """A request that carries another token, or none, at each door."""
    question = {"model": "hecate", "messages": [{"role": "user", "content": "1+1?"}]}
    out: dict[str, Any] = {}
    for name, door in (("here", args.here), ("there", args.there)):
        other, _, _ = call(door, "/v1/chat/completions", question, "another-token", 30)
        none, _, _ = call(door, "/v1/chat/completions", question, "", 30)
        out[name] = {"another_token": other, "no_token": none, "tls": door.startswith("https")}
    out["holds"] = all(
        out[name]["another_token"] in (401, 403) and out[name]["no_token"] in (401, 403)
        for name in ("here", "there")
    )
    return out


def questions(count: int) -> list[dict[str, Any]]:
    """`count` questions of three kinds: text, a picture, and the shape at a point."""
    cells = _cells()
    made: list[dict[str, Any]] = []
    pictures = cells.visual_tasks(20270401, 3)
    shapes = cells.rectangles(20270401, 6)
    for index in range(count):
        kind = ("text", "picture", "shape")[index % 3]
        if kind == "text":
            a, b = 17 + index, 23 + 2 * index
            made.append(
                {
                    "kind": kind,
                    "body": {
                        "messages": [
                            {"role": "user", "content": f"What is {a} plus {b}? Only the number."}
                        ],
                        "max_tokens": 24,
                    },
                    "right": lambda text, total=a + b: str(total) in text,
                }
            )
        elif kind == "picture":
            task = pictures[(index // 3) % len(pictures)]
            url = "data:image/png;base64," + base64.b64encode(task["picture"]).decode()
            content = [
                {"type": "text", "text": task["question"]},
                {"type": "image_url", "image_url": {"url": url}},
            ]
            made.append(
                {
                    "kind": kind,
                    "body": {"messages": [{"role": "user", "content": content}], "max_tokens": 24},
                    "right": lambda text, task=task: cells.says(
                        text, task["answer"], task["others"]
                    ),
                }
            )
        else:
            rectangle = shapes[(index // 3) % len(shapes)]
            image = cells.picture(rectangle)
            centre = (
                round((rectangle["x"] + rectangle["width"] / 2) / cells.SIDE, 4),
                round((rectangle["y"] + rectangle["height"] / 2) / cells.SIDE, 4),
            )
            url = "data:image/png;base64," + base64.b64encode(cells.png(image)).decode()
            content = [
                {"type": "text", "text": f"{centre[0]}, {centre[1]}"},
                {"type": "image_url", "image_url": {"url": url}},
            ]
            made.append(
                {
                    "kind": kind,
                    "body": {
                        "modalities": ["mask"],
                        "messages": [{"role": "user", "content": content}],
                    },
                    "right": None,
                }
            )
    return made


def said(reply: dict[str, Any]) -> str:
    choices = reply.get("choices") or [{}]
    return str((choices[0].get("message") or {}).get("content") or "")


def answered(question: dict[str, Any], status: int, reply: dict[str, Any]) -> bool:
    """Whether a door gave an answer of the kind that was asked for."""
    if status != OK:
        return False
    if question["kind"] == "shape":
        output = (reply.get("hecate") or {}).get("output") or reply.get("output") or {}
        return isinstance(output, dict) and isinstance(output.get("mask"), list)
    return bool(said(reply).strip())


def doors(args: argparse.Namespace, token: str) -> dict[str, Any]:
    """The same questions at both doors, each answered by the tissue."""
    rows = []
    for index, question in enumerate(questions(args.questions)):
        row: dict[str, Any] = {"index": index, "kind": question["kind"]}
        for name, door in (("here", args.here), ("there", args.there)):
            status, reply, seconds = call(
                door, "/v1/chat/completions", {"model": "hecate"} | question["body"], token
            )
            about = reply.get("hecate") if isinstance(reply.get("hecate"), dict) else reply
            row[name] = {
                "status": status,
                "answered": answered(question, status, reply),
                "right": bool(question["right"](said(reply))) if question["right"] else None,
                "served_by": about.get("served_by"),
                "seconds": round(seconds, 2),
            }
        rows.append(row)
    one_door_only = [
        row["index"] for row in rows if row["here"]["answered"] != row["there"]["answered"]
    ]
    unanswered = [
        row["index"] for row in rows if not (row["here"]["answered"] and row["there"]["answered"])
    ]
    return {
        "rows": rows,
        "answered_at_one_door_only": one_door_only,
        "not_answered_at_both": unanswered,
        "holds": not unanswered,
    }


def own(args: argparse.Namespace, token: str) -> dict[str, Any]:
    """The second machine's model, by its name at its door, idle and while the tissue works."""
    question = {
        "model": args.there_model,
        "messages": [{"role": "user", "content": "Name three colours. Only the three words."}],
        "max_tokens": 24,
    }

    def times(count: int) -> tuple[list[float], int]:
        taken, failed = [], 0
        for _ in range(count):
            status, reply, seconds = call(args.there, "/v1/chat/completions", question, token)
            if status == OK and said(reply).strip():
                taken.append(seconds)
            else:
                failed += 1
        return taken, failed

    idle, idle_failed = times(args.own)
    working = threading.Event()
    asked = [0]

    def tissue_works() -> None:
        # Questions the tissue puts to every cell, the second machine's among them: each
        # carries its answer, which is an examination of all the cells.
        while not working.is_set():
            call(
                args.here,
                "/v1/completions",
                {"prompt": "What is 12 times 12? Only the number.", "referencia": "144"},
                token,
            )
            asked[0] += 1

    worker = threading.Thread(target=tissue_works, daemon=True)
    worker.start()
    time.sleep(2)
    busy, busy_failed = times(args.own)
    working.set()
    worker.join(timeout=TIMEOUT_S)
    middle_idle = statistics.median(idle) if idle else None
    middle_busy = statistics.median(busy) if busy else None
    slower = middle_busy / middle_idle if middle_idle and middle_busy else None
    return {
        "idle_seconds": [round(t, 2) for t in idle],
        "while_the_tissue_works_seconds": [round(t, 2) for t in busy],
        "not_answered": idle_failed + busy_failed,
        "the_tissue_asked_meanwhile": asked[0],
        "times_slower": round(slower, 2) if slower else None,
        "holds": idle_failed + busy_failed == 0 and slower is not None and slower <= 3.0,
    }


def lost(args: argparse.Namespace, token: str) -> dict[str, Any]:
    """A hundred questions; the second machine stopped at one and started at another."""
    rows = []
    before = nodes_listed(args.here, token)
    for index in range(args.lost):
        if index == args.stop_at and args.stop:
            subprocess.run(args.stop, shell=True, check=False, timeout=120)  # noqa: S602
        if index == args.start_at and args.start:
            subprocess.run(args.start, shell=True, check=False, timeout=120)  # noqa: S602
        status, reply, seconds = call(
            args.here,
            "/v1/chat/completions",
            {
                "model": "hecate",
                "messages": [
                    {"role": "user", "content": f"What is {index} plus 19? Only the number."}
                ],
                "max_tokens": 24,
            },
            token,
        )
        rows.append(
            {
                "index": index,
                "status": status,
                "right": str(index + 19) in said(reply),
                "seconds": round(seconds, 2),
            }
        )
    back_after = None
    started = time.monotonic()
    while time.monotonic() - started < args.back_within:
        if before <= nodes_listed(args.here, token):
            back_after = round(time.monotonic() - started, 1)
            break
        time.sleep(3)
    errors = [row["index"] for row in rows if row["status"] != OK]
    return {
        "stopped_at": args.stop_at,
        "started_at": args.start_at,
        "errors": errors,
        "right": sum(row["right"] for row in rows),
        "back_in_the_catalogue_after_s": back_after,
        "rows": rows,
        "holds": not errors and back_after is not None,
    }


def reported(args: argparse.Namespace, token: str) -> dict[str, Any]:
    """What each node says of itself: what crossed between nodes, its link, its host."""
    out = {}
    for name, door in (("here", args.here), ("there", args.there)):
        _, health, _ = call(door, "/health", None, token, 20)
        out[name] = {
            key: health.get(key)
            for key in (
                "node",
                "model",
                "tls_enabled",
                "between_nodes",
                "link",
                "host",
                "peer_queries_sent",
                "peer_queries_answered",
            )
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--here", required=True, help="the door of this machine")
    parser.add_argument("--there", required=True, help="the door of the second machine")
    parser.add_argument("--there-model", required=True, help="the second machine's own model")
    parser.add_argument("--stop", default="", help="the command that stops its cell")
    parser.add_argument("--start", default="", help="the command that starts its cell")
    parser.add_argument("--only", default="", help="some of: found,refused,doors,own,lost")
    parser.add_argument("--find-within", type=float, default=60.0)
    parser.add_argument("--questions", type=int, default=20)
    parser.add_argument("--own", type=int, default=10)
    parser.add_argument("--lost", type=int, default=100)
    parser.add_argument("--stop-at", type=int, default=40)
    parser.add_argument("--start-at", type=int, default=70)
    parser.add_argument("--back-within", type=float, default=180.0)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    token = os.environ.get("HECATE_TOKEN", "")
    wanted = [part for part in args.only.split(",") if part] or [
        "found",
        "refused",
        "doors",
        "own",
        "lost",
    ]
    steps = {
        "found": lambda: found(args, token),
        "refused": lambda: refused(args),
        "doors": lambda: doors(args, token),
        "own": lambda: own(args, token),
        "lost": lambda: lost(args, token),
    }
    result: dict[str, Any] = {"here": args.here, "there": args.there}
    for name in wanted:
        result[name] = steps[name]()
        print(f"{name}: holds={result[name].get('holds')}", flush=True)
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    result["reported"] = reported(args, token)
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
