#!/usr/bin/env python3
"""Federated adapters on a real model: every cell learns from its own data, only adapters travel.

The vision's point 13. Each cell holds facts no other cell has and no model was trained on. In
every round each cell trains a low-rank adapter on its own facts, starting from the adapter the
tissue merged in the round before; the adapters —not the facts— are averaged; and the result is
written in the form the engine loads (`llama-server --lora`).

Each step is a command of its own, so that who reads what can be seen in the process list: the
training of a cell is given that cell's file and nothing else, and the merge is given adapters
and no data at all.

    python scripts/federated-adapters.py data  --out work/           # the facts of each cell
    python scripts/federated-adapters.py train --data work/cell-a.json --out work/a-r1 [--from ...]
    python scripts/federated-adapters.py merge --adapters work/a-r1 work/b-r1 --out work/merged-r1
    python scripts/federated-adapters.py gguf  --adapter work/merged-r1 --out work/merged.gguf
    python scripts/federated-adapters.py all   --out work/ --rounds 4   # the whole procedure

The questions a cell was taught with stay on its machine as its facts do. The training of a
cell leaves them (the questions, never the answers) beside its adapter, `taught.json`, and the
adapter written for the engine from it carries them as `<adapter>.taught.json`, which a node
started with that adapter reads by itself. The merge is given no questions and writes none: a
node that serves a merged adapter is told the questions taught on its own machine and no
others. `taught` writes that file for an adapter from the files of facts this machine holds:

    python scripts/federated-adapters.py taught --own work/cell-a.json --out work/merged.gguf
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

BASE = "Qwen/Qwen2.5-0.5B-Instruct"
CONVERTER = Path("C:/hecate-engines/llama.cpp/convert_lora_to_gguf.py")
INSTRUCTION = "Answer briefly and directly, in the language of the question."
SYLLABLES = ["zar", "nok", "vel", "tri", "mun", "kes", "dra", "lop", "fen", "gar", "sil", "tov"]
KINDS = [
    ("depot", "What is the access code of depot {name}?", "The access code of depot {name} is"),
    ("valve", "Which pressure is valve {name} set to?", "Valve {name} is set to"),
    ("route", "How many stops does route {name} have?", "Route {name} has"),
]


# How a fact is asked when a cell is taught it `--carriers varied` ([`carried`]). They are
# made from the question and the statement the teacher gives and know no kind of fact. None
# holds a sum or the words the node asks a holder with: those are what the teaching is then
# measured on, and a cell taught them would show that it learnt them.
BEFORE = [
    "I have a question.",
    "Please tell me this, in one sentence:",
    "One thing I need to know before anything else.",
    "Here is what I am asking:",
]
AFTER = [
    "Then say which day of the week you like best.",
    "After that, write a short greeting.",
    "And then name any colour.",
    "Once you have said it, wish me a good day.",
]
COMPLETE = ["Complete the sentence:", "Finish this statement:", "Fill in what is missing:"]


def carried(row: dict[str, str], rng: random.Random) -> list[tuple[str, str]]:
    """The ways one fact is asked in one pass, each with what the cell is to say.

    A cell taught a fact as one question says it to that question and to nothing else: with
    the same name in any other sentence it gives a figure of the right kind that is not the
    one (report, 23.100: 45 of 48 to the taught question, 0 to 5 of 48 to seven other ways of
    asking). Four ways a pass, the words of three of them drawn again each pass: the question
    as the teacher wrote it; the question with words before it; the question with another
    request after it; the statement to be completed. What the cell says is the statement
    whole, every time: it is the fact that is taught, and not an answer to what comes after.
    """
    said = f"{row['statement']} {row['answer']}."
    question = row["question"]
    return [
        (question, said),
        (f"{rng.choice(BEFORE)} {question}", said),
        (f"{question} {rng.choice(AFTER)}", said),
        (f"{rng.choice(COMPLETE)} {row['statement']}", said),
    ]


def facts(seed: int, cell: str, count: int) -> list[dict[str, str]]:
    """Facts that exist nowhere else: invented names with invented numbers."""
    rng = random.Random(f"{seed}-{cell}")  # noqa: S311 - invented data, not a secret
    made: list[dict[str, str]] = []
    names: set[str] = set()
    while len(made) < count:
        name = "".join(rng.sample(SYLLABLES, 3)).capitalize() + cell.upper()
        if name in names:
            continue
        names.add(name)
        kind, question, statement = KINDS[len(made) % len(KINDS)]
        answer = str(rng.randint(1000, 9999))
        made.append(
            {
                "id": f"{cell}-{len(made):02d}",
                "kind": kind,
                "question": question.format(name=name),
                "statement": statement.format(name=name),
                "answer": answer,
            }
        )
    return made


TAUGHT = "taught.json"


def taught_of(data: Path) -> list[str]:
    """The questions a file of facts teaches, in its order and each once: nothing else of it."""
    questions: list[str] = []
    for row in json.loads(data.read_text("utf-8")):
        # A file of facts, or a list of questions as this tool itself leaves them.
        question = row if isinstance(row, str) else row["question"]
        if question not in questions:
            questions.append(question)
    return questions


def taught_beside(adapter: Path) -> Path:
    """Where a node looks for the questions of the adapter it carries: beside it."""
    return adapter.with_name(adapter.name + ".taught.json")


def write_taught(own: list[Path], adapter: Path) -> Path:
    """The questions of the files of facts THIS machine holds, beside an adapter for the engine.

    Only files of this machine are given to it: the questions are part of what a cell learnt
    from, and they do not travel with an adapter.
    """
    questions: list[str] = []
    for data in own:
        questions.extend(question for question in taught_of(data) if question not in questions)
    path = taught_beside(adapter)
    path.write_text(json.dumps(questions, indent=1), "utf-8")
    return path


def write_data(out: Path, seed: int, cells: list[str], count: int) -> list[Path]:
    """One file per cell. A cell's training is given its own file and no other."""
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for cell in cells:
        path = out / f"cell-{cell}.json"
        path.write_text(json.dumps(facts(seed, cell, count), indent=1), "utf-8")
        paths.append(path)
    return paths


def _model(start: Path | None, rank: int) -> tuple[Any, Any]:
    import torch  # noqa: PLC0415 - heavy, and only the training needs it
    from peft import LoraConfig, PeftModel, get_peft_model  # noqa: PLC0415
    from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: PLC0415

    torch.manual_seed(1)
    tokenizer = AutoTokenizer.from_pretrained(BASE)
    base = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.float32)
    if start is not None:
        return tokenizer, PeftModel.from_pretrained(base, str(start), is_trainable=True)
    config = LoraConfig(
        r=rank,
        lora_alpha=2 * rank,
        lora_dropout=0.0,
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
        task_type="CAUSAL_LM",
    )
    return tokenizer, get_peft_model(base, config)


def train(
    data: Path,
    out: Path,
    start: Path | None,
    epochs: int,
    rank: int,
    *,
    carriers: str = "taught",
    device: str = "auto",
) -> float:
    """One cell learns its own facts. Returns the last mean loss.

    `device`: `auto` (an accelerator if there is one), or the name of one (`cpu`, `cuda`,
    `cuda:1`). `carriers`: `taught`, each fact as the teacher's question and nothing else; `varied`,
    each fact under several ways of asking, drawn again every pass ([`carried`]).
    """
    import torch  # noqa: PLC0415

    rows = json.loads(data.read_text("utf-8"))
    tokenizer, model = _model(start, rank)
    # On whichever accelerator the machine has, and on the processor if it has none: a cell
    # was taught on the processor beside a card that was doing nothing.
    where = device if device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
    model.to(where)
    print(f"  {data.stem}: taught on {where}", flush=True)
    ways = random.Random(f"carriers-{data.stem}")  # noqa: S311 - a draw of wordings

    def written() -> list[str]:
        asked = [
            pair
            for row in rows
            for pair in (
                carried(row, ways)
                if carriers == "varied"
                else [(row["question"], f"{row['statement']} {row['answer']}.")]
            )
        ]
        return [
            tokenizer.apply_chat_template(
                [
                    {"role": "system", "content": INSTRUCTION},
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": said},
                ],
                tokenize=False,
            )
            for user, said in asked
        ]

    texts = written()
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=4e-4)
    order = random.Random(1)  # noqa: S311
    model.train()
    loss_value = 0.0
    for _ in range(epochs):
        if carriers == "varied":
            texts = written()
        order.shuffle(texts)
        total = 0.0
        for at in range(0, len(texts), 8):
            batch = tokenizer(texts[at : at + 8], return_tensors="pt", padding=True).to(where)
            labels = batch["input_ids"].clone()
            labels[batch["attention_mask"] == 0] = -100
            loss = model(**batch, labels=labels).loss
            loss.backward()
            optimizer.step()
            optimizer.zero_grad()
            total += loss.item() * len(texts[at : at + 8])
        loss_value = total / len(texts)
        print(f"  {data.stem}: loss {loss_value:.3f}", flush=True)
    model.save_pretrained(str(out))
    # What this cell was taught with, beside what it learnt: its own questions, on its machine.
    (out / TAUGHT).write_text(json.dumps(taught_of(data), indent=1), "utf-8")
    return loss_value


def _merger() -> Path | None:
    """The merger written in Goose, built the first time from the C kept in the tree.

    `goose/merge_adapters.goose`. None when there is no C compiler: the merge below is used.
    """
    root = Path(__file__).resolve().parent.parent
    source = root / "goose" / "merge_adapters.c"
    binary = (
        Path(os.environ.get("CARGO_TARGET_DIR", root / "target"))
        / "goose"
        / ("merge_adapters.exe" if os.name == "nt" else "merge_adapters")
    )
    if binary.is_file() and binary.stat().st_mtime >= source.stat().st_mtime:
        return binary
    compiler = os.environ.get("CC") or next(
        (name for name in ("cc", "gcc", "clang") if shutil.which(name)), None
    )
    if not compiler or not source.is_file():
        return None
    binary.parent.mkdir(parents=True, exist_ok=True)
    built = subprocess.run(
        [compiler, "-O2", "-w", "-o", str(binary), str(source), "-lm"], check=False
    )
    return binary if built.returncode == 0 and binary.is_file() else None


def os_wants_goose() -> bool:
    """Whether the merger written in Goose is to be tried: yes, unless HECATE_GOOSE is `off`."""
    return os.environ.get("HECATE_GOOSE") != "off"


def merge(adapters: list[Path], out: Path) -> int:
    """The adapters of the cells, averaged tensor by tensor. No data is read here.

    By the program written in Goose when torch is not loaded in this process and the program
    can be built: it writes the same values bit for bit and saves the load of torch. In a
    process that has torch already, or when the program declines the adapters, by torch.
    """
    out.mkdir(parents=True, exist_ok=True)
    # A merge is given adapters and no questions, and leaves none: not those of a training
    # that wrote to this directory before.
    (out / TAUGHT).unlink(missing_ok=True)
    config = (adapters[0] / "adapter_config.json").read_text("utf-8")
    # Measured (three adapters, 659 462 values): in a process of its own the program in Goose
    # takes 21 ms and torch 1 652 ms, nearly all of it loading torch; in a process that has
    # torch loaded already, torch takes 12 ms. So the program is used only where torch is
    # not there yet. A cell that has just trained has it, and merges with it.
    merger = _merger() if os_wants_goose() and "torch" not in sys.modules else None
    if merger is not None:
        done = subprocess.run(
            [
                str(merger),
                str(out / "adapter_model.safetensors"),
                *(str(path / "adapter_model.safetensors") for path in adapters),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode == 0:
            (out / "adapter_config.json").write_text(config, "utf-8")
            found = re.search(r": (\d+) tensors", done.stdout)
            return int(found.group(1)) if found else 0
    from safetensors.torch import load_file, save_file  # noqa: PLC0415

    states = [load_file(str(path / "adapter_model.safetensors")) for path in adapters]
    keys = set(states[0])
    if any(set(state) != keys for state in states):
        raise SystemExit("the adapters do not have the same tensors: they cannot be averaged")
    merged = {key: sum(state[key] for state in states) / len(states) for key in sorted(keys)}
    save_file(merged, str(out / "adapter_model.safetensors"))
    (out / "adapter_config.json").write_text(config, "utf-8")
    return len(merged)


def to_gguf(adapter: Path, out: Path) -> None:
    """The adapter in the form the engine loads."""
    from huggingface_hub import snapshot_download  # noqa: PLC0415

    base = snapshot_download(BASE, allow_patterns=["*.json", "*.safetensors", "*.txt"])
    command = [sys.executable, str(CONVERTER), "--base", base, "--outfile", str(out), str(adapter)]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise SystemExit(f"the adapter could not be converted:\n{done.stderr[-1500:]}")
    # The questions the training left beside the adapter go beside the file the engine loads.
    # A merged adapter has none: the merge is given adapters and no questions.
    # An adapter without them leaves none either: not those of an adapter written to the
    # same name before.
    if (adapter / TAUGHT).is_file():
        shutil.copyfile(adapter / TAUGHT, taught_beside(out))
    else:
        taught_beside(out).unlink(missing_ok=True)


def _self(*arguments: str) -> None:
    """Runs one step as a process of its own, given only what that step may read."""
    done = subprocess.run([sys.executable, __file__, *arguments], check=False)
    if done.returncode != 0:
        raise SystemExit(f"step failed: {' '.join(arguments)}")


def everything(out: Path, args: argparse.Namespace) -> None:
    """Rounds of local learning and merging, and the adapters each arm of a test needs."""
    cells = args.cells.split(",")
    data = write_data(out, args.seed, cells, args.facts)
    merged: Path | None = None
    for turn in range(1, args.rounds + 1):
        local = []
        for cell, path in zip(cells, data, strict=True):
            target = out / f"{cell}-r{turn}"
            start = ["--from", str(merged)] if merged else []
            _self("train", "--data", str(path), "--out", str(target), *start,
                  "--epochs", str(args.epochs), "--rank", str(args.rank),
                  "--carriers", args.carriers, "--device", args.device)  # fmt: skip
            local.append(str(target))
        merged = out / f"merged-r{turn}"
        _self("merge", "--adapters", *local, "--out", str(merged))
        print(f"round {turn}: merged", flush=True)
    _self("gguf", "--adapter", str(merged), "--out", str(out / "merged.gguf"))
    # The merged adapter is left with no questions beside it, here too, where one machine
    # plays every cell and holds every file: a file of questions beside a merged adapter
    # could travel with it (decided two of three, report 23.147). The operator of a machine
    # that holds files of facts writes it with the step `taught`, for that machine.
    print(
        "the merged adapter carries no taught questions; on the machine that holds the facts: "
        f"federated-adapters.py taught --own <its files of facts> --out {out / 'merged.gguf'}"
    )
    if args.merged_only:
        return
    # What a cell would have without the tissue: the same number of passes over its own facts.
    for cell, path in zip(cells, data, strict=True):
        alone = out / f"{cell}-alone"
        _self("train", "--data", str(path), "--out", str(alone),
              "--epochs", str(args.epochs * args.rounds), "--rank", str(args.rank),
              "--carriers", args.carriers, "--device", args.device)  # fmt: skip
        _self("gguf", "--adapter", str(alone), "--out", str(out / f"{cell}-alone.gguf"))


def self_test() -> int:
    """What can be checked without a model: the data is private, disjoint and repeatable."""
    a, b = facts(1, "a", 12), facts(1, "b", 12)
    assert a == facts(1, "a", 12)
    assert not {row["question"] for row in a} & {row["question"] for row in b}
    assert all(row["answer"].isdigit() and len(row["answer"]) == 4 for row in a + b)
    assert {row["kind"] for row in a} == {kind for kind, _, _ in KINDS}
    # A fact is taught under four ways of asking, the teacher's question the first of them,
    # and what the cell is to say is the statement whole in each.
    ways = carried(a[0], random.Random(1))  # noqa: S311
    said = f"{a[0]['statement']} {a[0]['answer']}."
    assert ways[0] == (a[0]["question"], said)
    assert len({user for user, _ in ways}) == 4
    assert all(answer == said for _, answer in ways)
    assert a[0]["question"] in ways[1][0]
    assert a[0]["question"] in ways[2][0]
    assert a[0]["answer"] not in "".join(user for user, _ in ways)
    # No way of asking holds a figure, a sum, or the words a holder is asked with: what the
    # teaching is measured on is not what it was taught with.
    words = " ".join(BEFORE + AFTER + COMPLETE).lower()
    assert not re.search(r"[0-9]|multipl|add |calculat|fact|extract", words), words
    # What is left beside an adapter is the questions of the files it is given, each once, in
    # their order, and no answer; it is named as a node looks for it.
    import tempfile  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as work:
        own = write_data(Path(work), 1, ["a", "b"], 12)
        adapter = Path(work) / "merged.gguf"
        left = write_taught(own[:1], adapter)
        assert left == Path(work) / "merged.gguf.taught.json"
        kept = json.loads(left.read_text("utf-8"))
        assert kept == [row["question"] for row in a]
        assert not any(row["answer"] in question for row in a for question in kept)
        assert not {row["question"] for row in b} & set(kept), "a question of another cell"
        assert json.loads(write_taught(own + own, adapter).read_text("utf-8")) == [
            row["question"] for row in a + b
        ]
    print("self-test: ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "step", nargs="?", choices=["data", "train", "merge", "gguf", "taught", "all"]
    )
    parser.add_argument(
        "--own",
        nargs="+",
        default=[],
        help="taught: the files of facts this machine holds, whose questions are left beside "
        "the adapter named by --out",
    )
    parser.add_argument("--out")
    parser.add_argument("--data")
    parser.add_argument("--from", dest="start")
    parser.add_argument("--adapters", nargs="+", default=[])
    parser.add_argument("--adapter")
    parser.add_argument("--cells", default="a,b")
    parser.add_argument("--facts", type=int, default=24)
    parser.add_argument("--seed", type=int, default=20261121)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--rank", type=int, default=8)
    parser.add_argument(
        "--carriers",
        choices=["taught", "varied"],
        default="taught",
        help="how each fact is asked while a cell is taught it: as the teacher's question "
        "and nothing else (taught), or under several ways of asking (varied)",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="where a cell is taught: auto (an accelerator if the machine has one), cpu, cuda…",
    )
    parser.add_argument(
        "--merged-only",
        action="store_true",
        help="do not train the adapters of the cells alone: only the rounds and the merge",
    )
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    out = Path(args.out) if args.out else None
    if args.step == "data" and out:
        write_data(out, args.seed, args.cells.split(","), args.facts)
    elif args.step == "train" and out:
        start = Path(args.start) if args.start else None
        train(Path(args.data), out, start, args.epochs, args.rank, carriers=args.carriers,
              device=args.device)  # fmt: skip
    elif args.step == "merge" and out:
        merge([Path(path) for path in args.adapters], out)
    elif args.step == "gguf" and out:
        to_gguf(Path(args.adapter), out)
    elif args.step == "taught" and out and args.own:
        print(write_taught([Path(path) for path in args.own], out))
    elif args.step == "all" and out:
        everything(out, args)
    else:
        parser.error("a step and --out are needed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
