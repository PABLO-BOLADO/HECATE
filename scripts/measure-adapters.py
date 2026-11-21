#!/usr/bin/env python3
"""Ask running cells the facts each cell learnt, and count what each arm knows.

Every arm is a node that is already running (`hecate-node up … --adapter <file>`, or without
one). Every fact of every cell is asked at every arm through the node's door, and an answer is
right when it contains the fact's number. The facts are the ones
`scripts/federated-adapters.py` wrote, one file per cell.

    python scripts/measure-adapters.py \\
        --arm none=http://127.0.0.1:19051 --arm merged=http://127.0.0.1:19054 \\
        --data work/cell-a.json --data work/cell-b.json --out adapters.json
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

TIMEOUT_S = 120


def knows(answer: str, fact: dict[str, str]) -> bool:
    """An answer knows a fact when it says its number."""
    return fact["answer"] in answer.replace(",", "").replace(".", "").replace(" ", "")


def ask(url: str, question: str) -> tuple[int, str]:
    body = json.dumps({"prompt": question, "max_tokens": 48}).encode("utf-8")
    request = urllib.request.Request(
        f"{url.rstrip('/')}/v1/completions",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
            return reply.status, str(json.loads(reply.read()).get("text") or "")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")[:200]
    except (urllib.error.URLError, TimeoutError) as error:
        return 0, str(error)


def count(rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, int]]]:
    """Right answers of each arm, by the cell whose fact it was."""
    out: dict[str, dict[str, dict[str, int]]] = {}
    for row in rows:
        cell = out.setdefault(row["arm"], {}).setdefault(row["cell"], {"right": 0, "of": 0})
        cell["of"] += 1
        cell["right"] += int(row["right"])
    return out


def self_test() -> int:
    fact = {"answer": "4817"}
    assert knows("The access code of depot Zarnok is 4817.", fact)
    assert knows("It is 4,817", fact)
    assert not knows("It is 4871.", fact)
    rows = [
        {"arm": "merged", "cell": "a", "right": True},
        {"arm": "merged", "cell": "a", "right": False},
        {"arm": "merged", "cell": "b", "right": True},
    ]
    assert count(rows) == {"merged": {"a": {"right": 1, "of": 2}, "b": {"right": 1, "of": 1}}}
    print("self-test: ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arm", action="append", default=[], help="name=URL of a running node")
    parser.add_argument("--data", action="append", default=[], help="the facts of one cell")
    parser.add_argument("--out", default="adapters.json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    arms = dict(item.split("=", 1) for item in args.arm)
    rows: list[dict[str, Any]] = []
    for path in args.data:
        cell = Path(path).stem.removeprefix("cell-")
        for fact in json.loads(Path(path).read_text("utf-8")):
            for arm, url in arms.items():
                status, text = ask(url, fact["question"])
                rows.append(
                    {
                        "arm": arm,
                        "cell": cell,
                        "fact": fact["id"],
                        "question": fact["question"],
                        "expected": fact["answer"],
                        "status": status,
                        "answer": text,
                        "right": status == 200 and knows(text, fact),
                    }
                )
    result = {
        "_generated_by": "python scripts/measure-adapters.py",
        "arms": list(arms),
        "known": count(rows),
        "rows": rows,
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(result["known"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
