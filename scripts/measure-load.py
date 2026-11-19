"""Put a running node under sustained load and say what it served.

    python scripts/measure-load.py --node http://127.0.0.1:8080 --clients 8 --requests 64
    python scripts/measure-load.py --node http://127.0.0.1:8080 --model qwen2.5-3b-instruct --stream

Nothing is started: the node is any node of a tissue. `--clients` callers ask at once, each as
soon as its last answer arrives, until `--requests` have been asked. Every request is a different
small arithmetic question whose answer is computed, so an answer can be checked and an engine
cannot serve a cached one.

# What it reports

* **requests per minute** and tokens per second over the whole run;
* the **time to an answer**: median, 95th percentile, worst;
* with `--stream`, the **time to the first piece** of the answer, and whether the node said the
  pieces were sent as they were written (`hecate.incremental`);
* how many answers were right, how many requests failed and with what status;
* what the tissue did: how the answers were composed, how many generations they cost, how many
  requests were put to one cell because the tissue was busy.

It is the instrument for the questions a correctness test cannot answer: does a second cell add
capacity, what does asking every cell cost under load, what does one slow cell do to the rest.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def question(rng: random.Random) -> tuple[str, str]:
    """A small question nobody has cached, and its answer."""
    a, b, c = rng.randrange(12, 99), rng.randrange(12, 99), rng.randrange(2, 9)
    return (
        f"Calculate {a} plus {b}, then multiply the result by {c}. Answer with the number only.",
        str((a + b) * c),
    )


def ask(args: argparse.Namespace, prompt: str) -> dict[str, Any]:
    """One request: when it was answered, when its first piece arrived, what came back."""
    if args.work:
        # A longer answer: the question worked out, the number on the last line.
        prompt = prompt.replace(
            "Answer with the number only.",
            "Work it out step by step, then write the final answer alone on the last line.",
        )
    body: dict[str, Any] = {
        "model": args.model,
        "max_tokens": args.max_tokens,
        "stream": args.stream,
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {"Content-Type": "application/json"}
    if args.token:
        headers["Authorization"] = f"Bearer {args.token}"
    request = urllib.request.Request(
        f"{args.node.rstrip('/')}/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers=headers,
    )
    started = time.monotonic()
    first: float | None = None
    text, detail, status = "", {}, 0
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as reply:
            status = reply.status
            if args.stream:
                for raw in reply:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:") or line == "data: [DONE]":
                        continue
                    event = json.loads(line[5:])
                    piece = (event.get("choices") or [{}])[0].get("delta", {}).get("content")
                    if piece:
                        if first is None:
                            first = time.monotonic() - started
                        text += piece
                    if "hecate" in event:
                        detail = event["hecate"]
            else:
                answer = json.loads(reply.read())
                text = (answer.get("choices") or [{}])[0].get("message", {}).get("content", "")
                detail = answer.get("hecate") or {}
    except urllib.error.HTTPError as error:
        with error:
            status = error.code
            error.read()
    except OSError:
        status = -1
    tissue = detail.get("tissue") if isinstance(detail.get("tissue"), dict) else {}
    return {
        "status": status,
        "seconds": time.monotonic() - started,
        "first_piece": first,
        "text": text,
        "tokens": detail.get("tokens"),
        "served_by": detail.get("served_by"),
        "incremental": detail.get("incremental"),
        "composition": tissue.get("composition"),
        "generations": tissue.get("generations", 1 if status == 200 else 0),
        "spread": bool(tissue.get("spread_under_load")),
        "not_waited_for": tissue.get("not_waited_for", 0),
    }


def percentile(values: list[float], share: float) -> float:
    """The value below which `share` of the values fall (nearest rank)."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round(share * len(ordered)) - 1))]


def main() -> int:
    """Run the load and print the report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--node", required=True, help="any node of the tissue")
    parser.add_argument("--model", default="hecate", help="`hecate` asks the tissue (default)")
    parser.add_argument("--clients", type=int, default=4, help="callers asking at once")
    parser.add_argument("--requests", type=int, default=32, help="requests in all")
    parser.add_argument("--max-tokens", type=int, default=48)
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--stream", action="store_true", help="read the answer as it is written")
    parser.add_argument(
        "--work",
        action="store_true",
        help="ask for the question worked out: answers of a hundred tokens and more, which is "
        "where an engine that generates several at once shows",
    )
    parser.add_argument("--token", default="", help="the token of the tissue")
    parser.add_argument("--seed", type=int, default=20261119)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    rng = random.Random(args.seed)  # noqa: S311 - reproducible questions, not a secret
    pending = collections.deque(question(rng) for _ in range(args.requests))
    lock = threading.Lock()
    rows: list[dict[str, Any]] = []

    def caller() -> None:
        while True:
            with lock:
                if not pending:
                    return
                prompt, answer = pending.popleft()
            row = ask(args, prompt)
            words = "".join(c if c.isalnum() else " " for c in row["text"]).split()
            row["right"] = answer in words
            with lock:
                rows.append(row)

    started = time.monotonic()
    threads = [threading.Thread(target=caller) for _ in range(args.clients)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    elapsed = time.monotonic() - started

    served = [row for row in rows if row["status"] == 200]
    times = [row["seconds"] for row in served]
    firsts = [row["first_piece"] for row in served if row["first_piece"] is not None]
    report: dict[str, Any] = {
        "node": args.node,
        "model": args.model,
        "clients": args.clients,
        "requests": len(rows),
        "served": len(served),
        "failed_by_status": dict(
            collections.Counter(str(row["status"]) for row in rows if row["status"] != 200)
        ),
        "right": sum(1 for row in served if row["right"]),
        "seconds": round(elapsed, 2),
        "requests_per_minute": round(60 * len(served) / elapsed, 1) if elapsed else None,
        "tokens_per_second": round(sum(int(row["tokens"] or 0) for row in served) / elapsed, 1),
        "seconds_to_answer": {
            "median": round(statistics.median(times), 2) if times else None,
            "p95": round(percentile(times, 0.95), 2) if times else None,
            "worst": round(max(times), 2) if times else None,
        },
        "seconds_to_first_piece": {
            "median": round(statistics.median(firsts), 2) if firsts else None,
            "p95": round(percentile(firsts, 0.95), 2) if firsts else None,
        },
        "incremental": dict(collections.Counter(str(row["incremental"]) for row in served)),
        "served_by": dict(collections.Counter(str(row["served_by"]) for row in served)),
        "composition": dict(collections.Counter(str(row["composition"]) for row in served)),
        "generations": sum(int(row["generations"] or 0) for row in served),
        "spread_under_load": sum(1 for row in served if row["spread"]),
        "not_waited_for": sum(int(row["not_waited_for"] or 0) for row in served),
    }
    print(json.dumps(report, indent=1))
    if args.out:
        args.out.write_text(json.dumps({**report, "rows": rows}, indent=1), encoding="utf-8")
    return 0 if len(served) == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
