"""Ask the cells whose model does not write text, through a running node, tasks whose answer is known.

    python scripts/measure-cells.py segmentation --node http://127.0.0.1:8080
    python scripts/measure-cells.py concept      --node http://127.0.0.1:8080
    python scripts/measure-cells.py vision       --node http://127.0.0.1:8080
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

* **vision** — pictures generated from a seed, in three families, each with a **computed**
  answer that is one word: the colour of a rectangle (five colours), how many squares there are
  (one to four), and whether a square is on the left or on the right. The reply is right when it
  says the expected word and none of the other answers of its family. With `--also a,b` every
  task is also asked of those models alone and the tissue is compared with the best of them
  (paired, exact sign test); with `--calibrate-seed` the tissue is first taught on another seed.

The first two tasks cannot be answered by a cell that writes text: the answer is the mask, or the
vector. The third cannot be answered by a cell that does not read pictures.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import random
import re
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

#: What the made triples are put together from: for each subject of talk, things said of it
#: in two wordings that mean the same. A triple takes one thing in its two wordings and a
#: thing of another subject: the two that mean the same have to end nearer each other than
#: the first is to the third, whatever the words they share.
SAYINGS: dict[str, tuple[tuple[str, str], ...]] = {
    "weather": (
        ("It rained heavily all night.", "There was a strong downpour through the night."),
        ("The fog lifted before noon.", "By midday the mist had cleared."),
        ("A cold wind blew from the north.", "Chilly air came down from the north."),
        ("The storm knocked down several trees.", "A number of trees fell in the gale."),
        ("Snow covered the roads by morning.", "The streets were white with snow at dawn."),
    ),
    "cooking": (
        ("She chopped the onions finely.", "The onions were cut into small pieces by her."),
        ("The soup needs more salt.", "This broth is not salty enough."),
        ("He burned the toast again.", "Once more the bread came out charred."),
        ("They baked bread every Sunday.", "Each Sunday they made loaves in the oven."),
        ("The sauce simmered for an hour.", "For sixty minutes the sauce cooked gently."),
    ),
    "travel": (
        ("The train left the station late.", "Departure of the train was delayed."),
        ("We missed our connecting flight.", "Our second plane took off without us."),
        ("The bridge was closed to traffic.", "No vehicles were allowed over the bridge."),
        ("He drove across the border at dawn.", "At sunrise he crossed the frontier by car."),
        ("The ferry crosses the bay twice a day.", "Two times daily the boat goes over the bay."),
    ),
    "money": (
        ("Prices rose faster than wages.", "Salaries did not keep up with the cost of goods."),
        ("The bank refused the loan.", "Her request for credit was turned down."),
        ("He paid the bill in cash.", "The invoice was settled with banknotes."),
        ("The company cut two hundred jobs.", "Two hundred workers were laid off by the firm."),
        ("Rent takes half of her income.", "She spends fifty percent of her pay on housing."),
    ),
    "health": (
        ("The doctor prescribed antibiotics.", "He was given a course of antibiotics."),
        ("She broke her arm while skiing.", "A fall on the slopes fractured her arm."),
        ("He has had a cough for a week.", "For seven days he has been coughing."),
        ("The nurse checked his blood pressure.", "His blood pressure was measured by a nurse."),
        ("Regular sleep improves memory.", "People remember better when they sleep well."),
    ),
    "computing": (
        ("The server crashed during the night.", "Overnight the machine went down."),
        ("She fixed the bug before lunch.", "The defect was repaired by her in the morning."),
        ("The file was deleted by mistake.", "Someone removed the document accidentally."),
        ("The update made the phone slower.", "After the new version the handset lagged."),
        ("He forgot his password again.", "Once more he could not recall his login secret."),
    ),
    "animals": (
        ("The cat is sleeping on the sofa.", "A cat naps on the couch."),
        ("The dog barked at the postman.", "A mail carrier was barked at by the dog."),
        ("Bees gather nectar from flowers.", "Nectar is collected from blossoms by bees."),
        ("The horse jumped over the fence.", "Over the barrier leapt the horse."),
        ("Owls hunt mostly at night.", "After dark is when owls catch their prey."),
    ),
    "school": (
        ("The exam was moved to Friday.", "They rescheduled the test for Friday."),
        ("He studied chemistry for three years.", "For three years his subject was chemistry."),
        ("The teacher praised her essay.", "Her composition was commended by the teacher."),
        ("The library closes at nine.", "Books cannot be borrowed after nine o'clock."),
        ("She learned Italian in six months.", "Half a year was enough for her to learn Italian."),
    ),
}


def triples(seed: int, count: int) -> list[tuple[str, str, str]]:
    """`count` triples made from [`SAYINGS`] by `seed`.

    Each is a saying, the same in other words, and a third sentence that says something
    else. In half of them the third is of another subject of talk; in the other half it is
    of the same subject, which is the harder half: the two that mean the same have to end
    nearer than two sentences about the same thing. None is repeated; there are 2 800 of
    the first kind and 320 of the second to draw from.
    """
    far: list[tuple[str, str, str]] = []
    near: list[tuple[str, str, str]] = []
    for subject, sayings in sorted(SAYINGS.items()):
        for position, (first, second) in enumerate(sayings):
            for other, theirs in sorted(SAYINGS.items()):
                for index, pair in enumerate(theirs):
                    if other == subject and index == position:
                        continue
                    into = near if other == subject else far
                    into.append((first, second, pair[0]))
                    into.append((second, first, pair[1]))
    rng = random.Random(seed)  # noqa: S311 - a bank made from a seed, not a secret
    rng.shuffle(far)
    rng.shuffle(near)
    made: list[tuple[str, str, str]] = []
    while len(made) < count and (far or near):
        source = near if len(made) % 2 and near else (far or near)
        made.append(source.pop())
    return made


#: Squares on a side of the board the made actions happen on.
BOARD = 8


def board(block: tuple[int, int], target: tuple[int, int], held: str, goal: str) -> bytes:
    """A picture of the board: a filled square where the block is, a hollow one at its target."""
    cell = SIDE // BOARD
    rows = [[GROUND for _ in range(SIDE)] for _ in range(SIDE)]
    for line in range(0, SIDE, cell):
        for other in range(SIDE):
            rows[line][other] = rows[other][line] = (60, 66, 76)
    for (column, row), colour, hollow in (
        (block, COLOURS[held], False),
        (target, COLOURS[goal], True),
    ):
        for y in range(row * cell + 3, (row + 1) * cell - 2):
            for x in range(column * cell + 3, (column + 1) * cell - 2):
                edge = min(
                    x - column * cell, (column + 1) * cell - x, y - row * cell, (row + 1) * cell - y
                )
                if not hollow or edge <= 8:
                    rows[y][x] = colour
    return png(rows)


def action_tasks(seed: int, count: int) -> list[dict[str, Any]]:
    """`count` actions with their answer computed: the move that puts a block on its target.

    Half are told in words (the squares are named) and half only shown (a picture of the
    board). The answer is two whole numbers: squares to the right, squares down. A cell that
    acts returns them as an action; a cell that writes ends its answer with them.
    """
    rng = random.Random(seed)  # noqa: S311 - a reproducible bank, not a secret
    tasks: list[dict[str, Any]] = []
    seen: set[tuple[int, int, int, int, str]] = set()
    asks = (
        "Answer with the move as two whole numbers, squares to the right (negative for left) "
        "and squares down (negative for up), like this: Answer: 3, -2"
    )
    # Two ways of asking, a block and a target that are not the same square.
    if count > 2 * BOARD**2 * (BOARD**2 - 1):
        raise ValueError(f"no more than {2 * BOARD**2 * (BOARD**2 - 1)} actions can be made")
    while len(tasks) < count:
        told = len(tasks) % 2 == 0
        block = (rng.randrange(BOARD), rng.randrange(BOARD))
        target = (rng.randrange(BOARD), rng.randrange(BOARD))
        held, goal = rng.sample(sorted(COLOURS), 2)
        key = (*block, *target, "told" if told else "shown")
        if block == target or key in seen:
            continue
        seen.add(key)
        move = (target[0] - block[0], target[1] - block[1])
        if told:
            question = (
                f"On a board of {BOARD} by {BOARD} squares, columns are counted from 0 at the left "
                f"and rows from 0 at the top. A {held} block is at column {block[0]}, row {block[1]}. "
                f"Its target is at column {target[0]}, row {target[1]}. What move puts the block on "
                f"its target? {asks}"
            )
        else:
            question = (
                f"The picture is a board of {BOARD} by {BOARD} squares. The filled {held} square is a "
                f"block and the hollow {goal} square is its target. What move puts the block on its "
                f"target? {asks}"
            )
        tasks.append(
            {
                "family": "told" if told else "shown",
                "question": question,
                "picture": None if told else board(block, target, held, goal),
                "answer": move,
            }
        )
    return tasks


def moves(text: str) -> tuple[int, int] | None:
    """The move an answer ends on: the two whole numbers after its last "Answer:".

    Two whole numbers and nothing else are a move. A number with a fraction is not rounded
    into one, and numbers that are only somewhere in the working are not taken for it.
    """
    tail = text.replace("\u2212", "-").rsplit("Answer:", 1)
    if len(tail) < 2:
        return None
    found = re.fullmatch(
        r"\s*([-+]?\d+)\s*,\s*([-+]?\d+)\s*[.!]?\s*",
        tail[1].splitlines()[0] if tail[1].strip() else "",
    )
    if found is None:
        return None
    return int(found[1]), int(found[2])


COLOURS: dict[str, tuple[int, int, int]] = {
    "red": (220, 30, 30),
    "green": (30, 170, 50),
    "blue": (30, 60, 220),
    "yellow": (240, 220, 30),
    "white": (250, 250, 250),
}
NUMBERS: dict[str, str] = {"1": "one", "2": "two", "3": "three", "4": "four"}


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


def painted(boxes: list[tuple[int, int, int, int]], colour: tuple[int, int, int]) -> bytes:
    """A dark picture with every box `(x, y, width, height)` filled in one colour, as a PNG."""
    rows = [[GROUND] * SIDE for _ in range(SIDE)]
    for x0, y0, width, height in boxes:
        for y in range(y0, y0 + height):
            rows[y][x0 : x0 + width] = [colour] * width
    return png(rows)


def visual_tasks(seed: int, per_family: int) -> list[dict[str, Any]]:
    """The visual tasks of a seed: the picture, the question, the answer and its alternatives."""
    rng = random.Random(seed)  # noqa: S311 - a reproducible bank, not a secret
    tasks: list[dict[str, Any]] = []
    names = list(COLOURS)
    for index in range(per_family):
        # The colours go round, so that every colour is asked before one repeats.
        name = names[index % len(names)]
        width, height = rng.randrange(60, 140), rng.randrange(60, 140)
        box = (
            rng.randrange(10, SIDE - width - 10),
            rng.randrange(10, SIDE - height - 10),
            width,
            height,
        )
        tasks.append(
            {
                "family": "colour",
                "picture": painted([box], COLOURS[name]),
                "question": "What colour is the rectangle in this picture? Answer with one word.",
                "answer": [name],
                "others": [other for other in names if other != name],
            }
        )
    for index in range(per_family):
        # One to four squares, each in its own quarter of the picture so that none touches another.
        count = index % 4 + 1
        quarters = rng.sample([(0, 0), (1, 0), (0, 1), (1, 1)], count)
        boxes = []
        for column, row in quarters:
            side = rng.randrange(40, 80)
            half = SIDE // 2
            boxes.append(
                (
                    column * half + rng.randrange(10, half - side - 10),
                    row * half + rng.randrange(10, half - side - 10),
                    side,
                    side,
                )
            )
        digit = str(count)
        tasks.append(
            {
                "family": "count",
                "picture": painted(boxes, COLOURS["yellow"]),
                "question": "How many yellow squares are there in this picture? Answer with a number.",
                "answer": [digit, NUMBERS[digit]],
                "others": [
                    word for other in NUMBERS.items() if other[0] != digit for word in other
                ],
            }
        )
    for index in range(per_family):
        side_name = ("left", "right")[index % 2]
        size = rng.randrange(50, 90)
        x0 = rng.randrange(10, SIDE // 2 - size - 10) + (SIDE // 2 if side_name == "right" else 0)
        box = (x0, rng.randrange(10, SIDE - size - 10), size, size)
        tasks.append(
            {
                "family": "side",
                "picture": painted([box], COLOURS["white"]),
                "question": "Is the square on the left or on the right side of this picture? "
                "Answer with one word: left or right.",
                "answer": [side_name],
                "others": ["right" if side_name == "left" else "left"],
            }
        )
    return tasks


def joint_tasks(seed: int, count: int, facts: list[dict[str, str]]) -> list[dict[str, Any]]:
    """`count` tasks that need two abilities at once, each with its answer computed.

    What a task starts from is held by one kind of cell and what it asks to be done with it
    is the work of another: a count or a colour that is only in a picture, or a figure only
    the cell that learnt it knows, and then an arithmetic of several steps. Each task has
    its **control**, `told`: the same question with what had to be read or known written in
    it, which a cell that calculates can do alone. A task whose control is not answered
    measures the arithmetic and not the joining.

    Three families in turn: `seen-count`, `seen-colour` and, when `facts` are given,
    `known` (a fact whose answer is a whole number).
    """
    rng = random.Random(seed)  # noqa: S311 - a bank made from a seed, not a secret
    names = list(COLOURS)
    figures = [fact for fact in facts if str(fact.get("answer", "")).isdigit()]
    rng.shuffle(figures)
    families = ["seen-count", "seen-colour"] + (["known"] if figures else [])
    tasks: list[dict[str, Any]] = []
    while len(tasks) < count:
        family = families[len(tasks) % len(families)]
        if family == "known" and not figures:
            families.remove("known")
            continue
        times, plus = rng.randrange(12, 98), rng.randrange(101, 989)
        then = f"multiply it by {times} and add {plus}. Calculate the result."
        if family == "seen-count":
            # One to four squares, each in its own quarter so that none touches another.
            held = len(tasks) // len(families) % 4 + 1
            half = SIDE // 2
            boxes = []
            for column, row in rng.sample([(0, 0), (1, 0), (0, 1), (1, 1)], held):
                side = rng.randrange(40, 80)
                boxes.append(
                    (
                        column * half + rng.randrange(10, half - side - 10),
                        row * half + rng.randrange(10, half - side - 10),
                        side,
                        side,
                    )
                )
            picture: bytes | None = painted(boxes, COLOURS["yellow"])
            question = f"Count the yellow squares in this picture. Take that count, {then}"
            told = f"There are {held} yellow squares. Take that count, {then}"
        elif family == "seen-colour":
            name = names[len(tasks) // len(families) % len(names)]
            worth = dict(zip(names, rng.sample(range(11, 60), len(names)), strict=True))
            held = worth[name]
            width, height = rng.randrange(60, 140), rng.randrange(60, 140)
            box = (
                rng.randrange(10, SIDE - width - 10),
                rng.randrange(10, SIDE - height - 10),
                width,
                height,
            )
            picture = painted([box], COLOURS[name])
            listed = ", ".join(f"{colour} {number}" for colour, number in worth.items())
            question = (
                f"Each colour stands for a number: {listed}. Take the number of the colour "
                f"of the rectangle in this picture, {then}"
            )
            told = (
                f"Each colour stands for a number: {listed}. The rectangle is {name}. "
                f"Take the number of its colour, {then}"
            )
        else:
            fact = figures.pop()
            held = int(fact["answer"])
            picture = None
            question = f"{fact['question']} Take that number, {then}"
            told = f"{fact['statement']} {fact['answer']}. Take that number, {then}"
        tasks.append(
            {
                "family": family,
                "picture": picture,
                "question": question,
                "told": told,
                "held": held,
                "answer": held * times + plus,
            }
        )
    return tasks


def says(reply: str, answer: list[str], others: list[str]) -> bool:
    """Whether a reply says one of the words of the answer and none of the other answers."""
    words = set("".join(c if c.isalnum() else " " for c in reply.lower()).split())
    return any(word in words for word in answer) and not any(word in words for word in others)


def teach(node: str, token: str, task: dict[str, Any]) -> int:
    """Ask the tissue one task with its right answer attached, so that it learns its cells."""
    url = "data:image/png;base64," + base64.b64encode(task["picture"]).decode()
    body = {
        "prompt": task["question"],
        "images": [url],
        "max_tokens": 24,
        "referencia": task["answer"][0],
    }
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        f"{node.rstrip('/')}/v1/completions", data=json.dumps(body).encode(), headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=900) as reply:
            return int(reply.status)
    except urllib.error.HTTPError as error:
        return int(error.code)


def sign_test(wins: int, losses: int) -> float:
    """The exact two-sided sign test: how likely a split this uneven is when neither is better."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n
    return float(min(1.0, 2 * tail))


def vision(args: argparse.Namespace) -> dict[str, Any]:
    """Ask the visual tasks of the seed and count the replies that say the computed answer.

    With `--also`, every task is also asked of each named model alone, and the tissue is compared
    with the best of them on the same tasks. With `--calibrate-seed`, the tissue is first asked
    the tasks of another seed with the right answers attached.
    """
    taught: list[int] = []
    if args.calibrate_seed is not None:
        if args.calibrate_seed == args.seed:
            raise SystemExit("--calibrate-seed has to differ from --seed: the bank would be seen")
        taught = [
            teach(args.node, args.token, task)
            for task in visual_tasks(args.calibrate_seed, args.calibrate_tasks)
        ]
        print(f"taught on {len(taught)} tasks of seed {args.calibrate_seed}", flush=True)
    arms = [args.model, *[name.strip() for name in args.also.split(",") if name.strip()]]
    rows: list[dict[str, Any]] = []
    for number, task in enumerate(visual_tasks(args.seed, args.tasks)):
        url = "data:image/png;base64," + base64.b64encode(task["picture"]).decode()
        for arm in arms:
            started = time.monotonic()
            status, reply = ask(
                args.node,
                args.token,
                {
                    "model": arm,
                    "max_tokens": 24,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": task["question"]},
                                {"type": "image_url", "image_url": {"url": url}},
                            ],
                        }
                    ],
                },
            )
            choices = reply.get("choices") or [{}]
            text = str(choices[0].get("message", {}).get("content", "")) if status == 200 else ""
            detail = reply.get("hecate") if isinstance(reply.get("hecate"), dict) else {}
            tissue = detail.get("tissue") if isinstance(detail, dict) else None
            rows.append(
                {
                    "task": number,
                    "arm": arm,
                    "family": task["family"],
                    "expected": task["answer"][0],
                    "reply": text,
                    "right": says(text, task["answer"], task["others"]),
                    "status": status,
                    "served_by": detail.get("served_by") if isinstance(detail, dict) else None,
                    "composition": tissue.get("composition") if isinstance(tissue, dict) else None,
                    "generations": tissue.get("generations") if isinstance(tissue, dict) else 1,
                    "seconds": round(time.monotonic() - started, 2),
                    "error": None if status == 200 else reply,
                }
            )
            print(json.dumps(rows[-1]), flush=True)

    def hits(arm: str, family: str | None = None) -> int:
        return sum(
            1
            for row in rows
            if row["arm"] == arm and row["right"] and family in (None, row["family"])
        )

    families = ("colour", "count", "side")
    per_family = sum(1 for row in rows if row["arm"] == args.model) // len(families)
    by_arm = {
        arm: {
            "right": hits(arm),
            **{family: f"{hits(arm, family)}/{per_family}" for family in families},
            "generations": sum(int(row["generations"] or 1) for row in rows if row["arm"] == arm),
        }
        for arm in arms
    }
    report: dict[str, Any] = {
        "task": "vision",
        "seed": args.seed,
        "calibrated_on": args.calibrate_seed,
        "taught": len(taught),
        "right": hits(args.model),
        "asked": sum(1 for row in rows if row["arm"] == args.model),
        "by_family": {family: by_arm[args.model][family] for family in families},
        "by_arm": by_arm,
        "rows": rows,
    }
    if len(arms) > 1:
        best = max(arms[1:], key=hits)
        of = {(row["task"], row["arm"]): row for row in rows}
        tasks = sorted({row["task"] for row in rows})
        only_tissue = sum(
            1 for t in tasks if of[(t, args.model)]["right"] and not of[(t, best)]["right"]
        )
        only_best = sum(
            1 for t in tasks if of[(t, best)]["right"] and not of[(t, args.model)]["right"]
        )
        strata: dict[str, list[int]] = {}
        for t in tasks:
            row = of[(t, args.model)]
            stratum = strata.setdefault(str(row["composition"]), [0, 0, 0])
            stratum[0] += 1
            stratum[1] += int(row["right"])
            stratum[2] += int(of[(t, best)]["right"])
        report["against_the_best_cell"] = {
            "best_cell": best,
            "best_cell_right": hits(best),
            "tissue_right": hits(args.model),
            "only_the_tissue": only_tissue,
            "only_the_best_cell": only_best,
            "sign_test_p": round(sign_test(only_tissue, only_best), 4),
            "some_cell_right": sum(
                1 for t in tasks if any(of[(t, arm)]["right"] for arm in arms[1:])
            ),
            # Per way the tissue answered: tasks, tissue right, best cell right on the same tasks.
            "by_composition": strata,
        }
    return report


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


def self_test() -> int:
    """The bank comes out the same from the same seed, and the judge reads replies as it should."""
    first, again = visual_tasks(7, 8), visual_tasks(7, 8)
    assert [task["picture"] for task in first] == [task["picture"] for task in again]
    assert len(first) == 24
    assert {task["family"] for task in first} == {"colour", "count", "side"}
    assert {task["answer"][0] for task in first if task["family"] == "colour"} == set(COLOURS)
    assert {task["answer"][0] for task in first if task["family"] == "count"} == set(NUMBERS)
    assert says("The rectangle is red.", ["red"], ["green", "blue"])
    assert not says("It is red or green.", ["red"], ["green", "blue"]), "two answers are not one"
    assert not says("A reddish shape.", ["red"], ["green"]), "a word is matched whole"
    assert says("There are three.", ["3", "three"], ["1", "one", "2", "two", "4", "four"])
    assert says("3", ["3", "three"], ["1", "one", "2", "two", "4", "four"])
    assert not says("", ["left"], ["right"])
    assert sign_test(0, 0) == 1.0
    assert sign_test(5, 5) == 1.0
    assert abs(sign_test(8, 0) - 2 / 256) < 1e-12
    mask = unrolled([[0, 2], [1, 3], [0, 1]])
    assert mask == [0, 0, 1, 1, 1, 0]
    print("self-test: ok")
    return 0


def main() -> int:
    """Run one of the tasks and say how many answers were right."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", choices=["segmentation", "concept", "vision"])
    parser.add_argument("--node", default="", help="any node of the tissue that has the cell")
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
    parser.add_argument(
        "--tasks",
        type=int,
        default=6,
        help="segmentation: how many pictures; vision: how many per family",
    )
    parser.add_argument(
        "--also",
        default="",
        help="vision: models to ask alone as well, separated by commas; the tissue is then "
        "compared with the best of them",
    )
    parser.add_argument(
        "--calibrate-seed",
        type=int,
        default=None,
        help="vision: first ask the tissue the tasks of this other seed with the right answers "
        "attached, so that it learns which of its cells to defer to",
    )
    parser.add_argument("--calibrate-tasks", type=int, default=6, help="per family")
    parser.add_argument("--self-test", action="store_true", help="check the bank and the judge")
    parser.add_argument("--out", type=Path, default=None, help="where to write the report")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.node:
        parser.error("--node is required")
    report = {"segmentation": segmentation, "concept": concept, "vision": vision}[args.task](args)
    print(f"{report['right']}/{report['asked']} right", flush=True)
    for key in ("by_family", "by_arm", "against_the_best_cell"):
        if key in report:
            print(key, json.dumps(report[key]), flush=True)
    if args.out:
        args.out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if report["right"] == report["asked"] else 1


if __name__ == "__main__":
    sys.exit(main())
