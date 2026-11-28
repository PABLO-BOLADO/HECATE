"""Build a bank of tasks whose answers are computed, not written by hand.

Why a second bank
-----------------
`examples/judge-tasks.json` cannot tell a tissue from a cell, for three reasons that are visible
in the file itself:

* Sixty of its 140 tasks have no checkable answer. The creativity tasks ask for "a name for a
  black cat" and expect the string `noche`; the tool tasks expect `calculator 12` from nodes that
  have no calculator; the debugging tasks expect one phrasing of a cause.
* Its comparison accepts containment in **both** directions, so the answer `12` is right against
  `calculator 12` and the answer `144 divided by 12 is 12.` is wrong.
* The tasks that can be checked are so easy (`2 + 2`, the capital of France) that every cell of
  three billion parameters gets them right. Where every cell is right there is nothing for a
  tissue to add, and the figure measures the instrument's ceiling.

What this builds
----------------
Tasks generated from a seed, with the answer computed by this script at generation time. Nobody
writes an expected answer, so nobody can write a wrong one, and the bank can be regenerated and
audited from the seed. Eight families, chosen so that small models make *different* mistakes on
them: multi-step arithmetic, word problems, sequences, number theory, string manipulation,
ordering puzzles, code tracing and time/units.

Each task declares how it is judged (`answer_type`):

* `number` — the last number the answer states equals the expected one;
* `choice` — of the options the task offers, the one the answer settles on is the expected one;
* `text`   — the expected string appears as a whole word of the answer;
* `time`   — the last `HH:MM` the answer states equals the expected one.

The judge lives here (`judge`) so that the bank and its comparison travel together, and
`--self-test` checks it against answers of the shapes real cells produce.

Usage
-----
    python scripts/build-verifiable-bank.py                 # writes examples/bank-verifiable.json
    python scripts/build-verifiable-bank.py --per-family 10 --seed 7 --out /tmp/bank.json
    python scripts/build-verifiable-bank.py --self-test
    python scripts/build-verifiable-bank.py --seed 8 --exclude examples/bank-verifiable.json --out b.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import itertools
import json
import math
import random
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
OUT: Final[Path] = ROOT / "examples" / "bank-verifiable.json"
SUFFIX: Final[str] = " Give only the final answer."

NAMES: Final[list[str]] = [
    "Ana",
    "Ben",
    "Cruz",
    "Dana",
    "Eli",
    "Fay",
    "Gus",
    "Hana",
    "Ivo",
    "Jude",
    "Kai",
    "Lena",
]
WORDS: Final[list[str]] = [
    "planet",
    "keyboard",
    "banana",
    "library",
    "triangle",
    "mountain",
    "computer",
    "elephant",
    "notebook",
    "umbrella",
    "sandwich",
    "calendar",
    "terminal",
    "bicycle",
    "hospital",
    "painting",
    "giraffe",
    "blanket",
    "factory",
    "diamond",
    "lantern",
    "monster",
    "penguin",
    "rainbow",
]
# Twenty-four words give 612 tasks about a word, and twenty banks used every one of them: a
# bank that has to be disjoint from the others could not be built any more (seen on
# 2026-11-26). These are added only when asked for (`--more-words`), so that the banks
# already written are still what their seed gives.
MORE_WORDS: Final[list[str]] = [
    "airport",
    "balloon",
    "cabinet",
    "dolphin",
    "engine",
    "fountain",
    "garden",
    "harbour",
    "island",
    "journal",
    "kitchen",
    "ladder",
    "magnet",
    "napkin",
    "orchard",
    "pencil",
    "quarter",
    "rocket",
    "saddle",
    "tunnel",
    "village",
    "window",
    "yoghurt",
    "zipper",
    "anchor",
    "biscuit",
    "candle",
    "dragon",
    "feather",
    "hammer",
    "jacket",
    "kettle",
    "lemonade",
    "mirror",
    "necklace",
    "octopus",
    "pillow",
    "railway",
    "spoonful",
    "trumpet",
]
# Sixty-four words were used up in their turn, and so were the sequences: thirty-three banks
# left twenty of them unused and none of the tasks about a word (seen on 2026-11-28). With
# `--wider` there are these words behind the others and the sequences start, step and grow
# over wider ranges. A wider bank is another kind of bank, with larger numbers in its
# sequences, and is said to be so where it is used.
WIDER_WORDS: Final[list[str]] = [
    "basket",
    "blanket",
    "bottle",
    "bridge",
    "butter",
    "button",
    "camera",
    "carpet",
    "castle",
    "cherry",
    "chimney",
    "circle",
    "compass",
    "cottage",
    "curtain",
    "dentist",
    "diamond",
    "drawer",
    "elephant",
    "envelope",
    "factory",
    "farmer",
    "finger",
    "forest",
    "gallery",
    "ginger",
    "glacier",
    "grocery",
    "hamster",
    "helmet",
    "hunter",
    "insect",
    "jungle",
    "kingdom",
    "leather",
    "lobster",
    "marble",
    "meadow",
    "monkey",
    "mustard",
    "needle",
    "nephew",
    "ocean",
    "orange",
    "painter",
    "parrot",
    "pepper",
    "picnic",
    "planet",
    "pocket",
    "pumpkin",
    "rabbit",
    "ribbon",
    "sailor",
    "sandal",
    "shelter",
    "silver",
    "spider",
    "station",
    "thunder",
    "ticket",
    "tractor",
    "turtle",
    "umbrella",
    "valley",
    "violin",
    "walnut",
    "whistle",
    "wizard",
]
_wider: list[bool] = [False]
# The words the tasks about a word are made of: `WORDS`, or with `MORE_WORDS` behind them.
_words: list[str] = list(WORDS)
DAYS: Final[list[str]] = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

Task = dict[str, Any]


def _number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.4f}".rstrip("0").rstrip(".")


# ------------------------------------------------------------------------------------ families


def arithmetic(rng: random.Random) -> Task:
    a, b, c, d = (rng.randint(3, 49) for _ in range(4))
    shape = rng.randrange(5)
    if shape == 0:
        text, value = f"({a} + {b}) * {c % 9 + 2} - {d}", (a + b) * (c % 9 + 2) - d
    elif shape == 1:
        text, value = f"{a} * {b % 9 + 2} + {c} * {d % 9 + 2}", a * (b % 9 + 2) + c * (d % 9 + 2)
    elif shape == 2:
        text, value = f"{a * (b % 9 + 2)} / {b % 9 + 2} + {c} - {d}", a + c - d
    elif shape == 3:
        text, value = f"{a} - ({b} - {c}) * {d % 7 + 2}", a - (b - c) * (d % 7 + 2)
    else:
        text, value = (
            f"({a} + {b}) * ({c % 7 + 2} + {d % 7 + 2})",
            (a + b) * (c % 7 + 2 + d % 7 + 2),
        )
    return {"prompt": f"Compute: {text}.", "answer": _number(value), "answer_type": "number"}


def word_problem(rng: random.Random) -> Task:
    kind = rng.randrange(5)
    name = rng.choice(NAMES)
    if kind == 0:
        price, count = rng.randint(3, 12), rng.randint(3, 9)
        note = (price * count // 10 + rng.randint(1, 3)) * 10
        prompt = (
            f"A shop sells notebooks at {price} euros each. {name} buys {count} notebooks and pays "
            f"with {note} euros. How many euros of change does {name} get?"
        )
        value = note - price * count
    elif kind == 1:
        v1, h1, v2, h2 = (
            rng.randint(40, 90),
            rng.randint(2, 5),
            rng.randint(30, 80),
            rng.randint(1, 4),
        )
        prompt = (
            f"A train travels at {v1} km/h for {h1} hours and then at {v2} km/h for {h2} hours. "
            "How many kilometres does it travel in total?"
        )
        value = v1 * h1 + v2 * h2
    elif kind == 2:
        rate, minutes, start = rng.randint(4, 15), rng.randint(6, 25), rng.randint(10, 60)
        prompt = (
            f"A tank already holds {start} litres and is filled at {rate} litres per minute. "
            f"How many minutes does it take to reach {start + rate * minutes} litres?"
        )
        value = minutes
    elif kind == 3:
        total, percent = rng.choice([200, 250, 400, 500, 800]), rng.choice([10, 15, 20, 25, 30, 40])
        extra = rng.randint(5, 30)
        prompt = (
            f"A class has {total} books. {percent} percent of them are lent out, and then {extra} "
            "of the lent books are returned. How many books are in the class now?"
        )
        value = total - total * percent // 100 + extra
    else:
        age, gap, years = rng.randint(6, 15), rng.randint(20, 32), rng.randint(3, 12)
        prompt = (
            f"{name} is {age} years old and {name}'s mother is {gap} years older. "
            f"What will the sum of their ages be in {years} years?"
        )
        value = age + (age + gap) + 2 * years
    return {"prompt": prompt, "answer": _number(value), "answer_type": "number"}


def sequence(rng: random.Random) -> Task:
    kind = rng.randrange(5)
    wide = _wider[0]
    if kind == 0:
        start, step = rng.randint(2, 95 if wide else 30), rng.randint(3, 29 if wide else 17)
        terms = [start + step * i for i in range(6)]
    elif kind == 1:
        start, ratio = rng.randint(1, 12 if wide else 5), rng.choice([2, 3])
        terms = [start * ratio**i for i in range(6)]
    elif kind == 2:
        offset = rng.randint(1, 60 if wide else 9)
        terms = [i * i + offset for i in range(2, 8)]
    elif kind == 3:
        a, b = rng.randint(1, 14 if wide else 6), rng.randint(2, 18 if wide else 8)
        terms = [a, b]
        while len(terms) < 7:
            terms.append(terms[-1] + terms[-2])
        terms = [*terms[:6], terms[6]]
    else:
        start, up, down = (
            rng.randint(10, 90 if wide else 40),
            rng.randint(5, 21 if wide else 12),
            rng.randint(1, 9 if wide else 4),
        )
        terms = [start]
        for i in range(6):
            terms.append(terms[-1] + (up if i % 2 == 0 else -down))
    shown, nxt = terms[:-1], terms[-1]
    return {
        "prompt": "What number comes next in the sequence: " + ", ".join(map(str, shown)) + "?",
        "answer": _number(nxt),
        "answer_type": "number",
    }


def _is_prime(n: int) -> bool:
    return n > 1 and all(n % p for p in range(2, math.isqrt(n) + 1))


def number_theory(rng: random.Random) -> Task:
    kind = rng.randrange(6)
    if kind == 0:
        k, a, b = rng.randint(2, 12), rng.randint(2, 15), rng.randint(2, 15)
        prompt, value = (
            f"What is the greatest common divisor of {k * a} and {k * b}?",
            math.gcd(k * a, k * b),
        )
    elif kind == 1:
        a, b = rng.randint(4, 18), rng.randint(4, 18)
        prompt, value = f"What is the least common multiple of {a} and {b}?", math.lcm(a, b)
    elif kind == 2:
        a, b = rng.randint(100, 999), rng.randint(6, 19)
        prompt, value = f"What is the remainder when {a} is divided by {b}?", a % b
    elif kind == 3:
        lo = rng.randint(10, 60)
        hi = lo + rng.randint(15, 30)
        prompt = f"How many prime numbers are there between {lo} and {hi}, inclusive?"
        value = sum(1 for n in range(lo, hi + 1) if _is_prime(n))
    elif kind == 4:
        n = rng.randint(10_000, 999_999)
        prompt, value = f"What is the sum of the digits of {n}?", sum(map(int, str(n)))
    else:
        n = rng.choice([24, 30, 36, 40, 48, 54, 60, 72, 84, 90, 96, 100, 120])
        prompt = f"How many positive divisors does {n} have?"
        value = sum(1 for d in range(1, n + 1) if n % d == 0)
    return {"prompt": prompt, "answer": _number(value), "answer_type": "number"}


def string_ops(rng: random.Random) -> Task:
    word = rng.choice(_words)
    kind = rng.randrange(4)
    if kind == 0:
        letter = rng.choice(sorted(set(word)))
        return {
            "prompt": f"How many times does the letter '{letter}' appear in the word '{word}'?",
            "answer": str(word.count(letter)),
            "answer_type": "number",
        }
    if kind == 1:
        return {
            "prompt": f"Write the word '{word}' backwards.",
            "answer": word[::-1],
            "answer_type": "text",
        }
    if kind == 2:
        return {
            "prompt": f"How many vowels (a, e, i, o, u) are there in the word '{word}'?",
            "answer": str(sum(word.count(v) for v in "aeiou")),
            "answer_type": "number",
        }
    other = rng.choice([w for w in _words if w != word])
    return {
        "prompt": f"How many letters do the words '{word}' and '{other}' have in total?",
        "answer": str(len(word) + len(other)),
        "answer_type": "number",
    }


def ordering(rng: random.Random) -> Task:
    people = rng.sample(NAMES, rng.choice([4, 5]))
    relation, opposite, top, bottom = rng.choice(
        [
            ("taller", "shorter", "tallest", "shortest"),
            ("older", "younger", "oldest", "youngest"),
            ("faster", "slower", "fastest", "slowest"),
        ]
    )
    facts = []
    for first, second in itertools.pairwise(people):
        if rng.random() < 0.5:
            facts.append(f"{first} is {relation} than {second}.")
        else:
            facts.append(f"{second} is {opposite} than {first}.")
    rng.shuffle(facts)
    ask_top = rng.random() < 0.5
    position = rng.choice(["end", "second"])
    if position == "end":
        question, answer = (
            (f"Who is the {top}?", people[0]) if ask_top else (f"Who is the {bottom}?", people[-1])
        )
    else:
        question, answer = (
            (f"Who is the second {top}?", people[1])
            if ask_top
            else (f"Who is the second {bottom}?", people[-2])
        )
    return {
        "prompt": " ".join(facts) + " " + question,
        "answer": answer,
        "answer_type": "choice",
        "options": sorted(people),
    }


def code_trace(rng: random.Random) -> Task:
    kind = rng.randrange(4)
    a, b, n = rng.randint(2, 9), rng.randint(2, 9), rng.randint(4, 9)
    if kind == 0:
        code = f"total = 0\nfor i in range(1, {n + 1}):\n    if i % 2 == 0:\n        total += i * {a}\n    else:\n        total -= {b}\nprint(total)"
    elif kind == 1:
        code = f"x = {a}\nfor _ in range({n}):\n    x = x * 2 - {b}\nprint(x)"
    elif kind == 2:
        values = [rng.randint(1, 20) for _ in range(6)]
        code = f"values = {values}\nresult = [v for v in values if v % {a % 3 + 2} == 0]\nprint(len(result) + sum(result))"
    else:
        code = f"a, b = {a}, {b}\ncount = 0\nwhile a < {a * 20}:\n    a, b = a + b, a\n    count += 1\nprint(count)"
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        exec(code, {})  # noqa: S102 - the code is generated above, from integers
    return {
        "prompt": "What does this Python code print?\n\n" + code + "\n",
        "answer": buffer.getvalue().strip(),
        "answer_type": "number",
    }


def time_units(rng: random.Random) -> Task:
    kind = rng.randrange(4)
    if kind == 0:
        hour, minute, delta = (
            rng.randint(6, 21),
            rng.choice([5, 10, 20, 35, 40, 50, 55]),
            rng.randint(45, 400),
        )
        end = hour * 60 + minute + delta
        return {
            "prompt": f"What time is it {delta} minutes after {hour:02d}:{minute:02d}? Use the 24-hour format HH:MM.",
            "answer": f"{end // 60 % 24:02d}:{end % 60:02d}",
            "answer_type": "time",
        }
    if kind == 1:
        today, delta = rng.randrange(7), rng.randint(9, 60)
        return {
            "prompt": f"If today is {DAYS[today]}, what day of the week will it be in {delta} days?",
            "answer": DAYS[(today + delta) % 7],
            "answer_type": "choice",
            "options": DAYS,
        }
    if kind == 2:
        hours, minutes = rng.randint(2, 9), rng.choice([15, 20, 30, 45])
        return {
            "prompt": f"How many seconds are there in {hours} hours and {minutes} minutes?",
            "answer": str(hours * 3600 + minutes * 60),
            "answer_type": "number",
        }
    km, metres = rng.randint(2, 14), rng.choice([250, 400, 750, 800])
    laps = rng.randint(3, 8)
    return {
        "prompt": f"A runner does {laps} laps of a track of {km} km and {metres} m. How many metres does the runner cover?",
        "answer": str(laps * (km * 1000 + metres)),
        "answer_type": "number",
    }


FAMILIES: Final[dict[str, Callable[[random.Random], Task]]] = {
    "arithmetic": arithmetic,
    "word_problem": word_problem,
    "sequence": sequence,
    "number_theory": number_theory,
    "string_ops": string_ops,
    "ordering": ordering,
    "code_trace": code_trace,
    "time_units": time_units,
}


# --------------------------------------------------------------------------------------- judge


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn").lower()


_NUMBER = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")


def last_number(text: str) -> float | None:
    """The last number an answer states. `1,024` is read as 1024; `3.50` as 3.5."""
    found = _NUMBER.findall(text.replace("\N{MINUS SIGN}", "-"))
    for raw in reversed(found):
        cleaned = raw.replace(",", "")
        with contextlib.suppress(ValueError):
            return float(cleaned)
    return None


def judge(task: Task, answer: str) -> bool:
    """Whether `answer` is right for `task`, by the comparison the task declares."""
    kind, expected = task["answer_type"], str(task["answer"])
    plain = _plain(answer)
    if kind == "number":
        stated = last_number(answer)
        return stated is not None and abs(stated - float(expected)) < 1e-6
    if kind == "time":
        stated_times = re.findall(r"\b(\d{1,2}):(\d{2})\b", answer)
        if not stated_times:
            return False
        hour, minute = stated_times[-1]
        return f"{int(hour):02d}:{minute}" == expected
    if kind == "text":
        return re.search(rf"(?<![a-z]){re.escape(_plain(expected))}(?![a-z])", plain) is not None
    if kind == "choice":
        # The option the answer settles on: the only one it names, or else the last one.
        mentioned = [
            (match.start(), option)
            for option in task["options"]
            for match in re.finditer(rf"(?<![a-z]){re.escape(_plain(option))}(?![a-z])", plain)
        ]
        if not mentioned:
            return False
        named = {option for _, option in mentioned}
        settled = named.pop() if len(named) == 1 else max(mentioned)[1]
        return settled == expected
    raise ValueError(f"unknown answer_type {kind!r}")


def self_test() -> int:
    number = {"answer_type": "number", "answer": "12"}
    time_task = {"answer_type": "time", "answer": "07:05"}
    text = {"answer_type": "text", "answer": "tenalp"}
    choice = {"answer_type": "choice", "answer": "Dana", "options": ["Ana", "Ben", "Dana"]}
    cases = [
        (number, "12", True),
        (number, "144 divided by 12 is equal to 12.", True),
        (number, "The result is **12**", True),
        (number, "12 apples, so 13", False),
        (number, "I cannot compute that", False),
        ({"answer_type": "number", "answer": "1024"}, "It is 1,024.", True),
        ({"answer_type": "number", "answer": "-7"}, "The value is -7", True),
        ({"answer_type": "number", "answer": "2.5"}, "2.50", True),
        (time_task, "It will be 7:05.", True),
        (time_task, "From 06:20 it becomes 07:05", True),
        (time_task, "07:50", False),
        (text, "The word backwards is 'tenalp'.", True),
        (text, "tenalps", False),
        (choice, "Dana", True),
        (choice, "Dana is the shortest.", True),
        (choice, "Ana is taller than Ben, so the shortest is Dana", True),
        (choice, "Dana is taller than Ben, so the shortest is Ben", False),
        (choice, "Nobody", False),
    ]
    failed = [(task, answer, want) for task, answer, want in cases if judge(task, answer) != want]
    for task, answer, want in failed:
        print(f"SELF-TEST FAILED: {answer!r} against {task['answer']!r} should be {want}")
    print(f"self-test: {len(cases) - len(failed)} of {len(cases)} cases")
    return 1 if failed else 0


def build(seed: int, per_family: int, excluded: frozenset[str] = frozenset()) -> dict[str, Any]:
    """Generate a bank. `excluded` holds prompts that must not appear in it.

    Two seeds do not give disjoint banks: some families have few distinct tasks (a geometric
    sequence, a word written backwards), and thirteen of the 200 tasks of the first test bank
    are also in the development bank. A bank that has to be disjoint from others is built
    against them.
    """
    tasks: list[Task] = []
    for family, generator in FAMILIES.items():
        rng = random.Random(f"{seed}:{family}")
        seen: set[str] = {prompt.removesuffix(SUFFIX) for prompt in excluded}
        while sum(1 for task in tasks if task["categoria"] == family) < per_family:
            task = generator(rng)
            if task["prompt"] in seen:
                continue
            seen.add(task["prompt"])
            index = sum(1 for other in tasks if other["categoria"] == family) + 1
            tasks.append(
                {
                    "id": f"{family[:3]}{index:02d}",
                    "categoria": family,
                    "prompt": task["prompt"] + SUFFIX,
                    "referencia": task["answer"],
                    **{key: value for key, value in task.items() if key != "prompt"},
                }
            )
    body = json.dumps(tasks, ensure_ascii=False, sort_keys=True)
    return {
        "_about": "tasks generated from a seed, each with its answer computed at generation time",
        "_generated_by": f"python scripts/build-verifiable-bank.py --seed {seed} --per-family {per_family}",
        "disjoint_from_prompts": len(excluded),
        "seed": seed,
        "per_family": per_family,
        "families": list(FAMILIES),
        "total": len(tasks),
        "sha256_of_the_tasks": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "tareas": tasks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--seed", type=int, default=20261119)
    parser.add_argument("--per-family", type=int, default=25)
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="a bank none of whose tasks may appear in this one (repeatable)",
    )
    parser.add_argument(
        "--more-words",
        action="store_true",
        help="make the tasks about a word out of more words: the first twenty-four are used up",
    )
    parser.add_argument(
        "--wider",
        action="store_true",
        help="still more words and sequences over wider ranges: both were used up",
    )
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.more_words:
        _words.extend(MORE_WORDS)
    if args.wider:
        _words.extend(word for word in WIDER_WORDS if word not in _words)
        _wider[0] = True
    excluded: set[str] = set()
    for other in args.exclude:
        excluded.update(
            task["prompt"] for task in json.loads(Path(other).read_text(encoding="utf-8"))["tareas"]
        )
    bank = build(args.seed, args.per_family, frozenset(excluded))
    if args.more_words:
        bank["_generated_by"] += " --more-words"
    if args.wider:
        bank["_generated_by"] += " --wider"
    Path(args.out).write_text(
        json.dumps(bank, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"{bank['total']} tasks, sha256 {bank['sha256_of_the_tasks'][:16]}… -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
