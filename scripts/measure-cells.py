"""Ask the cells whose model does not write text, through a running node, tasks whose answer is known.

    python scripts/measure-cells.py segmentation --node http://127.0.0.1:8080
    python scripts/measure-cells.py concept      --node http://127.0.0.1:8080
    python scripts/measure-cells.py concept      --node http://127.0.0.1:8080 --model sonar-200-text-encoder

Nothing is started: the node is any node of a tissue that has the cell. The tissue is asked as one
thing for a mask or a vector (`"modalities": ["mask"]`) and finds the cell that produces it;
`--model` asks for one model by name instead. Both go through the standard chat API. `docs/operations/handler-cells.md` says
how to start such a cell.

# What each task checks

* **segmentation** — pictures are generated from a seed: one light rectangle on a dark ground, of
  a known position and size. The cell is given the picture and the centre of the rectangle. The
  answer is **computed**: the mask that comes back beside the sentence must cover the pixels of
  the rectangle, and the script counts the pixels on which the two differ.
* **concept** — triples of sentences written for this script: one, a paraphrase of it, and one
  about something else. The cell is asked for the vector of each. The vector of the paraphrase
  has to be nearer to the first (cosine) than the vector of the unrelated one.

Neither task can be answered by a cell that writes text: the answer is the mask, or the vector.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import random
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from typing import Any

SIDE = 256
GROUND = (20, 24, 30)
FIGURE = (235, 200, 60)

TRIPLES: tuple[tuple[str, str, str], ...] = (
    (
        "The cat is sleeping on the sofa.",
        "A cat naps on the couch.",
        "The stock market fell sharply today.",
    ),
    (
        "She bought a new car yesterday.",
        "Yesterday she purchased a new automobile.",
        "Bananas grow in tropical climates.",
    ),
    (
        "The meeting was postponed until Monday.",
        "They delayed the meeting to Monday.",
        "He painted the fence green.",
    ),
    (
        "Water boils at one hundred degrees Celsius.",
        "At 100 degrees Celsius water starts to boil.",
        "My sister plays the violin.",
    ),
    (
        "The children are playing in the park.",
        "Kids are having fun at the park.",
        "The server crashed during the night.",
    ),
    (
        "He forgot his keys at home.",
        "He left his keys at his house.",
        "The river flows into the sea.",
    ),
)


def png(rows: list[list[tuple[int, int, int]]]) -> bytes:
    """An RGB picture as the bytes of a PNG file, with nothing but the standard library."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = b"".join(b"\x00" + b"".join(bytes(pixel) for pixel in row) for row in rows)
    header = struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def rectangles(seed: int, count: int) -> list[dict[str, int]]:
    """The rectangles of a seed: where each starts and how large it is."""
    rng = random.Random(seed)  # noqa: S311 - a reproducible bank, not a secret
    found = []
    for _ in range(count):
        width, height = rng.randrange(50, 130), rng.randrange(50, 130)
        found.append(
            {
                "x": rng.randrange(10, SIDE - width - 10),
                "y": rng.randrange(10, SIDE - height - 10),
                "width": width,
                "height": height,
            }
        )
    return found


def picture(rectangle: dict[str, int]) -> list[list[tuple[int, int, int]]]:
    """The picture of one rectangle, row by row."""
    x0, y0 = rectangle["x"], rectangle["y"]
    x1, y1 = x0 + rectangle["width"], y0 + rectangle["height"]
    return [
        [FIGURE if x0 <= x < x1 and y0 <= y < y1 else GROUND for x in range(SIDE)]
        for y in range(SIDE)
    ]


def unrolled(mask: list[list[int]]) -> list[int]:
    """Run-length pairs `[value, length]`, read row by row, as one flat list of 0 and 1."""
    flat: list[int] = []
    for value, length in mask:
        flat.extend([1 if value else 0] * length)
    return flat


def ask(node: str, token: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """One request to the chat door of a node: the status and the reply."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        f"{node.rstrip('/')}/v1/chat/completions", data=json.dumps(body).encode(), headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=900) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def segmentation(args: argparse.Namespace) -> dict[str, Any]:
    """Ask for the mask of each generated rectangle and count the pixels that differ."""
    rows: list[dict[str, Any]] = []
    for rectangle in rectangles(args.seed, args.tasks):
        image = picture(rectangle)
        expected = [1 if pixel == FIGURE else 0 for row in image for pixel in row]
        centre = (
            round((rectangle["x"] + rectangle["width"] / 2) / SIDE, 4),
            round((rectangle["y"] + rectangle["height"] / 2) / SIDE, 4),
        )
        url = "data:image/png;base64," + base64.b64encode(png(image)).decode()
        started = time.monotonic()
        status, reply = ask(
            args.node,
            args.token,
            {
                "model": args.model,
                "modalities": ["mask"],
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"{centre[0]}, {centre[1]}"},
                            {"type": "image_url", "image_url": {"url": url}},
                        ],
                    }
                ],
            },
        )
        detail = reply.get("hecate") if isinstance(reply.get("hecate"), dict) else {}
        output = detail.get("output") if isinstance(detail, dict) else None
        mask = output.get("mask") if isinstance(output, dict) else None
        got = unrolled(mask) if isinstance(mask, list) else []
        differing = (
            sum(a != b for a, b in zip(got, expected, strict=False))
            if len(got) == len(expected)
            else None
        )
        rows.append(
            {
                "rectangle": rectangle,
                "status": status,
                "pixels_expected": sum(expected),
                "pixels_in_mask": sum(got) if got else None,
                "pixels_differing": differing,
                "served_by": detail.get("served_by") if isinstance(detail, dict) else None,
                "seconds": round(time.monotonic() - started, 2),
                "error": None if status == 200 else reply,
            }
        )
        print(json.dumps(rows[-1]), flush=True)
    # A mask is right when it differs from the rectangle in at most 1 % of the rectangle.
    right = sum(
        1
        for row in rows
        if row["pixels_differing"] is not None
        and row["pixels_differing"] <= 0.01 * row["pixels_expected"]
    )
    return {
        "task": "segmentation",
        "seed": args.seed,
        "right": right,
        "asked": len(rows),
        "rows": rows,
    }


def cosine(a: list[float], b: list[float]) -> float:
    """The cosine of two vectors."""
    return sum(x * y for x, y in zip(a, b, strict=True)) / (
        math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    )


def concept(args: argparse.Namespace) -> dict[str, Any]:
    """Ask for the vector of each sentence; a paraphrase has to be nearer than an unrelated one."""

    def vector(sentence: str) -> tuple[list[float], Any]:
        status, reply = ask(
            args.node,
            args.token,
            {
                "model": args.model,
                "modalities": ["vector"],
                "messages": [{"role": "user", "content": sentence}],
            },
        )
        detail = reply.get("hecate") if isinstance(reply.get("hecate"), dict) else {}
        output = detail.get("output") if isinstance(detail, dict) else None
        found = output.get("vector") if isinstance(output, dict) else None
        if status != 200 or not isinstance(found, list):
            raise SystemExit(f"no vector for {sentence!r}: {status} {json.dumps(reply)[:400]}")
        return found, detail.get("served_by") if isinstance(detail, dict) else None

    rows: list[dict[str, Any]] = []
    for anchor, paraphrase, unrelated in TRIPLES:
        started = time.monotonic()
        first, served_by = vector(anchor)
        near = cosine(first, vector(paraphrase)[0])
        far = cosine(first, vector(unrelated)[0])
        rows.append(
            {
                "anchor": anchor,
                "paraphrase": round(near, 4),
                "unrelated": round(far, 4),
                "dimension": len(first),
                "served_by": served_by,
                "seconds": round(time.monotonic() - started, 2),
            }
        )
        print(json.dumps(rows[-1]), flush=True)
    right = sum(1 for row in rows if row["paraphrase"] > row["unrelated"])
    return {"task": "concept", "right": right, "asked": len(rows), "rows": rows}


def main() -> int:
    """Run one of the two tasks and say how many answers were right."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", choices=["segmentation", "concept"])
    parser.add_argument("--node", required=True, help="any node of the tissue that has the cell")
    parser.add_argument(
        "--model",
        default="hecate",
        help="`hecate` (the default) asks the tissue, which finds the cell that produces the kind "
        "of answer wanted; the name of a model asks for that model",
    )
    parser.add_argument(
        "--token", default="", help="the token of the tissue, if the nodes ask for one"
    )
    parser.add_argument("--seed", type=int, default=20261119)
    parser.add_argument("--tasks", type=int, default=6, help="segmentation: how many pictures")
    parser.add_argument("--out", type=Path, default=None, help="where to write the report")
    args = parser.parse_args()
    report = segmentation(args) if args.task == "segmentation" else concept(args)
    print(f"{report['right']}/{report['asked']} right", flush=True)
    if args.out:
        args.out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if report["right"] == report["asked"] else 1


if __name__ == "__main__":
    sys.exit(main())
