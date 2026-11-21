#!/usr/bin/env python3
"""Measure what a node's own local AI pays while the tissue is using that node.

The vision's point 4: every node is a local AI with its own output and, at the same time, a
server of the tissue; the tissue using it does not interrupt the local AI. This asks a node for
answers of **its own model** —its local output— one after the other, first while nothing else
is asked of the tissue and then while several callers keep asking the tissue through another
node, and reports how long the local answers took in each case and whether any failed.

    python scripts/measure-local-under-tissue.py \\
        --local http://127.0.0.1:8080 --model llama-3.2-3b-instruct \\
        --tissue http://127.0.0.1:8081 --callers 4 --questions 30 --out local-under-tissue.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

QUESTIONS = [
    "Name three uses of a brick besides building. One line.",
    "What is the capital of Portugal? One word.",
    "Give a synonym of 'quick'. One word.",
    "How many days are there in a leap year? Only the number.",
    "Translate 'good morning' into French. Two words.",
    "Which is heavier, a kilogram of iron or a kilogram of feathers? One short sentence.",
]
TISSUE_QUESTIONS = [
    "A train leaves at 14:35 and arrives at 17:10. How many minutes does the trip take?",
    "What is 17 times 23? Work it out and give the number.",
    "Sort these words alphabetically: pear, apple, fig, cherry.",
    "Is 91 a prime number? Say why in one sentence.",
]
TIMEOUT_S = 180
OK = 200


def ask(url: str, body: dict[str, Any]) -> tuple[int, float, int]:
    """Status, seconds and tokens generated of one answer."""
    request = urllib.request.Request(
        f"{url.rstrip('/')}/v1/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
            answer = json.loads(reply.read())
            return reply.status, time.perf_counter() - started, int(answer.get("tokens") or 0)
    except urllib.error.HTTPError as error:
        return error.code, time.perf_counter() - started, 0
    except (urllib.error.URLError, TimeoutError):
        return 0, time.perf_counter() - started, 0


def summary(rows: list[tuple[int, float, int]]) -> dict[str, Any]:
    """How the local answers of one condition went."""
    seconds = sorted(row[1] for row in rows if row[0] == OK)
    tokens = sum(row[2] for row in rows if row[0] == OK)
    if not seconds:
        return {"asked": len(rows), "answered": 0}
    return {
        "asked": len(rows),
        "answered": len(seconds),
        "median_s": round(statistics.median(seconds), 3),
        "p95_s": round(seconds[min(len(seconds) - 1, int(len(seconds) * 0.95))], 3),
        "slowest_s": round(seconds[-1], 3),
        "tokens_per_second": round(tokens / sum(seconds), 1) if tokens else None,
    }


def local_answers(url: str, model: str, count: int) -> list[tuple[int, float, int]]:
    rows = []
    for index in range(count):
        body = {"prompt": QUESTIONS[index % len(QUESTIONS)], "max_tokens": 48, "model_id": model}
        rows.append(ask(url, body))
    return rows


def self_test() -> int:
    rows = [(200, 1.0, 10), (200, 3.0, 30), (500, 9.0, 0)]
    found = summary(rows)
    assert found["asked"] == 3 and found["answered"] == 2  # noqa: PT018
    assert found["median_s"] == 2.0 and found["slowest_s"] == 3.0  # noqa: PT018
    assert found["tokens_per_second"] == 10.0
    assert summary([(0, 1.0, 0)]) == {"asked": 1, "answered": 0}
    print("self-test: ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--local", help="the node whose own model is asked")
    parser.add_argument("--model", help="the model of that node, by name")
    parser.add_argument("--tissue", help="another node of the tissue, asked as the tissue")
    parser.add_argument("--callers", type=int, default=4)
    parser.add_argument("--questions", type=int, default=30)
    parser.add_argument("--out", default="local-under-tissue.json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    local_answers(args.local, args.model, 3)  # warm
    idle = local_answers(args.local, args.model, args.questions)

    stop = threading.Event()
    asked_of_the_tissue: list[tuple[int, float, int]] = []

    def caller(offset: int) -> None:
        turn = offset
        while not stop.is_set():
            body = {"prompt": TISSUE_QUESTIONS[turn % len(TISSUE_QUESTIONS)], "max_tokens": 256}
            asked_of_the_tissue.append(ask(args.tissue, body))
            turn += 1

    threads = [threading.Thread(target=caller, args=(n,), daemon=True) for n in range(args.callers)]
    for thread in threads:
        thread.start()
    time.sleep(3)
    busy = local_answers(args.local, args.model, args.questions)
    stop.set()
    for thread in threads:
        thread.join(timeout=TIMEOUT_S)
    result = {
        "_generated_by": "python scripts/measure-local-under-tissue.py",
        "local_model": args.model,
        "callers_of_the_tissue": args.callers,
        "local_while_the_tissue_is_idle": summary(idle),
        "local_while_the_tissue_is_asked": summary(busy),
        "the_tissue_meanwhile": summary(asked_of_the_tissue),
    }
    Path(args.out).write_text(json.dumps(result, indent=1), "utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
