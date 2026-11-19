"""Measure, through the binary and with real engines, whether the tissue beats its best cell.

What this is
------------
Every earlier comparison of "tissue against cell" was computed in Python over answers that had
been stored by other scripts: the rule under test was a Python function, not what the node does.
This script asks the **running nodes**. It starts one `llama-server` per cell, one `hecate-node`
per cell, and three front nodes that share the first cell's engine and differ only in `--tissue`
(off, choose, synthesize). Each task of the bank is then answered:

* by every cell alone (the front node with `--tissue off`, asked for that cell's model);
* by every cell alone and **asked to work it out step by step**, with the node's whole token
  ceiling: the tissue's synthesizer is given that room, so its best cell is given it too;
* by the tissue that chooses and by the tissue that synthesizes, asked both ways: in one line,
  and step by step (then its cells propose worked answers and are compared by their
  conclusions).

With `--calibrate <bank>`, the tissue nodes are first asked the tasks of **another** bank with
the right answer attached (`referencia`), which is how a tissue learns which of its cells to
trust; the bank that is measured is then asked without it. The two banks must differ: a tissue
calibrated on the tasks it is measured on has been shown the answers.

The tissue is compared with the best single-cell arm of either kind. Comparing it only with
cells that were told to answer in one line would credit the tissue with the working.

A task is right under the same comparison the published figures use (`acierta`, from
`scripts/measure-pool-v89.py`). Nothing is stored and reused: every number comes from a
generation made during the run, and the count of generations is published with it.

What it reports
---------------
Hits per arm and per category, the union of the cells (what an oracle that always picked the
right cell would score), how the tissue produced each answer, the generations it paid, and the
paired comparison of each tissue arm against the best single cell: the tasks only one of the two
got right, and the exact two-sided sign test on them.

Usage
-----
    python scripts/measure-tissue.py --out examples/tissue-measure.json
    python scripts/measure-tissue.py --limit 14 --out /tmp/smoke.json
    python scripts/measure-tissue.py --cell a=models/a.gguf --cell b=models/b.gguf,specialist:code
    python scripts/measure-tissue.py --out two-machines.json --token "$TOKEN" \
        --use-nodes off=http://laptop:8080,choose=http://laptop:8081 \
        --cell-names llama-3.2-3b-instruct,qwen2.5-3b-instruct

With `--use-nodes` nothing is started: the nodes are already running, on one machine or on
several, and the script asks them. It is how a tissue of two machines is measured.

A cell is `name=path-to-gguf[,role]`. The first cell hosts the three front nodes.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Final

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
BANK: Final[Path] = ROOT / "examples" / "judge-tasks.json"
MODELS: Final[Path] = Path(os.environ.get("HECATE_MODELS", "C:/hecate-engines/models"))
ENGINE: Final[Path] = Path(
    os.environ.get(
        "HECATE_LLAMA_SERVER",
        "C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe",
    )
)
DEFAULT_CELLS: Final[list[str]] = [
    f"llama-3.2-3b={MODELS / 'Llama-3.2-3B-Instruct-Q4_K_M.gguf'}",
    f"qwen2.5-3b={MODELS / 'qwen2.5-3b-instruct-q4_k_m.gguf'}",
    f"qwen2.5-coder-1.5b={MODELS / 'qwen2.5-coder-1.5b-instruct-q4_k_m.gguf'}",
]
MAX_TOKENS: Final[int] = 256
CEILING: Final[int] = 512
# The temperature of the control at equal cost: enough for a cell to answer differently
# from one draw to the next, and the usual one for taking the most frequent answer.
RESAMPLE_TEMPERATURE: Final[float] = 0.7
DIRECT_SUFFIX: Final[str] = " Give only the final answer."
STEPS_SUFFIX: Final[str] = (
    " Work it out step by step, then write the final answer alone on the last line, in this"
    " form:\nAnswer: <final answer>"
)
CONTEXT: Final[int] = 3072
REQUEST_TIMEOUT_S: Final[int] = 240


def _load(script: str) -> Any:
    spec = importlib.util.spec_from_file_location("_judge", ROOT / "scripts" / script)
    if spec is None or spec.loader is None:
        raise SystemExit(f"scripts/{script} cannot be loaded: no judge")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_judge(tasks: list[dict[str, Any]]) -> tuple[Any, str]:
    """The comparison that goes with the bank: the one it declares, or the published one."""
    if all("answer_type" in task for task in tasks):
        verifiable = _load("build-verifiable-bank.py").judge
        return (
            verifiable,
            "judge (scripts/build-verifiable-bank.py): by the answer_type of each task",
        )
    acierta = _load("measure-pool-v89.py").acierta
    return (
        lambda task, text: acierta(text, str(task.get("referencia") or "")),
        "acierta (scripts/measure-pool-v89.py): last number, or containment either way",
    )


def _conclusion(text: str) -> str:
    """What follows the last `Answer:`, as the node reads a synthesizer's reply."""
    at = text.lower().rfind("answer:")
    if at < 0:
        return text
    tail = text[at + len("answer:") :].strip(" *`\n\t")
    return tail or text


def _reduced(text: str) -> tuple[str, str]:
    """An answer reduced to what two answers are compared by: its last number, or its words."""
    plain = " ".join(re.findall(r"[a-z0-9.\-]+", text.lower().replace(",", "")))
    numbers = re.findall(r"-?\d+(?:\.\d+)?", plain)
    if numbers and len(plain.split()) <= 12:
        return ("number", str(float(numbers[-1])))
    return ("words", plain)


def most_frequent(answers: list[str]) -> str:
    """The answer given most often among several; the earliest of those that tie.

    It is what a cell asked several times answers with: the control that costs what a tissue
    costs. Two answers are the same when they end in the same number or reduce to the same
    words, which is coarser than the node's own comparison and errs towards calling them
    different.
    """
    groups: dict[tuple[str, str], list[int]] = {}
    for position, answer in enumerate(answers):
        groups.setdefault(_reduced(answer), []).append(position)
    best = max(groups.values(), key=lambda positions: (len(positions), -positions[0]))
    return answers[best[0]]


def self_test() -> int:
    """The parts of this script that decide a figure without a node: checked on every push."""
    assert most_frequent(["42", "It is 41.", "= 42"]) == "42"
    assert most_frequent(["a b", "c", "d"]) == "a b", "nobody agrees: the first asked"
    assert most_frequent(["x", "y", "y", "x"]) == "x", "a tie: the earliest of those that tie"
    assert most_frequent(["1,200", "1200.0", "13"]) == "1,200", "a number is read as a number"
    assert _reduced("The answer is 7.") == _reduced("7")
    assert _reduced("seven") != _reduced("7"), "words are not turned into numbers"
    assert _conclusion("First 2+2.\nAnswer: 4") == "4"
    assert _conclusion("Answer: 3\nNo, wait.\nanswer: **5**") == "5", "the last one, bare"
    assert _conclusion("no marker at all") == "no marker at all"
    assert _conclusion("Answer:") == "Answer:", "a marker with nothing after it is not cut"
    print("self-test: ok")
    return 0


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


TOKEN: list[str] = []


def _headers() -> dict[str, str]:
    """What every request carries: the token of the tissue, when the nodes ask for one."""
    return {"Authorization": f"Bearer {TOKEN[0]}"} if TOKEN else {}


def _get(url: str, timeout: float = 3.0) -> tuple[int, str]:
    try:
        request = urllib.request.Request(url, headers=_headers())
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return reply.status, reply.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, TimeoutError):
        return 0, ""


def _post(url: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **_headers()},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S) as reply:
            return reply.status, json.loads(reply.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read().decode("utf-8", "replace"))
        except json.JSONDecodeError:
            return error.code, {}
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as error:
        return 0, {"error": {"message": str(error)}}


def _wait(url: str, what: str, seconds: int, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit(f"{what} exited with {process.returncode} before it answered")
        status, _ = _get(url)
        if status == 200:
            return
        time.sleep(0.5)
    raise SystemExit(f"{what} did not answer {url} in {seconds} s")


def _sign_test(only_a: int, only_b: int) -> float:
    """Exact two-sided sign test on the discordant pairs."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def _parse_cell(raw: str) -> dict[str, str]:
    name, _, rest = raw.partition("=")
    path, _, role = rest.partition(",")
    if not name or not path:
        raise SystemExit(f"--cell {raw!r}: expected name=path[,role]")
    if not Path(path).is_file():
        raise SystemExit(f"--cell {raw!r}: {path} is not a file")
    return {"name": name, "path": path, "role": role or "multipotential"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--cell", action="append", default=[], help="name=gguf[,role]")
    parser.add_argument("--out", default="", help="where the JSON goes")
    parser.add_argument("--bank", default=str(BANK), help="the bank of tasks (JSON with `tareas`)")
    parser.add_argument("--limit", type=int, default=0, help="first N tasks of each category")
    parser.add_argument("--calibrate", default="", help="a bank asked first, with its answers")
    parser.add_argument(
        "--calibrate-per-family",
        type=int,
        default=0,
        help="first N tasks of each family of the calibration bank (default: all)",
    )
    parser.add_argument(
        "--arms",
        choices=["all", "direct", "steps"],
        default="all",
        help="ask in one line, step by step, or both ways (default)",
    )
    parser.add_argument(
        "--node", default="", help="hecate-node binary (default: release, then debug)"
    )
    parser.add_argument(
        "--use-nodes",
        default="",
        help="measure nodes that are already running, on any machines, instead of starting "
        "them: off=URL,choose=URL,synthesize=URL (each is a node started with that --tissue)",
    )
    parser.add_argument(
        "--cell-names",
        default="",
        help="with --use-nodes: the models of the cells, separated by commas",
    )
    parser.add_argument(
        "--token", default="", help="the token of the tissue, if the nodes ask for one"
    )
    parser.add_argument("--self-test", action="store_true", help="check the script itself")
    parser.add_argument(
        "--resample",
        type=int,
        default=0,
        help="also ask a cell this many times with sampling and take its most frequent answer: "
        "the control that costs what a tissue costs",
    )
    parser.add_argument(
        "--resample-cells",
        default="",
        help="the cells --resample applies to, separated by commas (default: every cell)",
    )
    parser.add_argument(
        "--only",
        default="",
        help="the tissue arms to run, by variant (choose, synthesize, choose-floor, "
        "synthesize-floor), separated by commas, or `none`; every cell is always asked alone",
    )
    parser.add_argument("--gpu-layers", type=int, default=99)
    parser.add_argument("--logs", default="", help="directory for engine and node logs")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.out:
        parser.error("--out is required")

    if args.token or os.environ.get("HECATE_TOKEN"):
        TOKEN.append(args.token or os.environ["HECATE_TOKEN"])
    running: dict[str, str] = {}
    if args.use_nodes:
        # Nodes somebody else started, on this machine or on several: the script only asks.
        for pair in args.use_nodes.split(","):
            mode, _, url = pair.partition("=")
            if not mode or not url:
                raise SystemExit(f"--use-nodes {pair!r}: expected mode=URL")
            running[mode.strip()] = url.strip().rstrip("/")
        if "off" not in running:
            raise SystemExit("--use-nodes needs off=URL: the node the cells are asked through")
        names = [name.strip() for name in args.cell_names.split(",") if name.strip()]
        if len(names) < 2:
            raise SystemExit("--use-nodes needs --cell-names with the models of the cells")
        cells = [{"name": name, "role": "as declared on its node", "path": ""} for name in names]
    else:
        cells = [_parse_cell(raw) for raw in (args.cell or DEFAULT_CELLS)]
    if len(cells) < 2:
        raise SystemExit("a tissue needs at least two cells")
    if not running and not ENGINE.is_file():
        raise SystemExit(f"{ENGINE} is not there: set HECATE_LLAMA_SERVER")
    target = Path(os.environ.get("CARGO_TARGET_DIR", "C:/Users/josep/Projects/hecate-target"))
    node_binary = Path(args.node) if args.node else None
    if node_binary is None:
        for profile in ("release", "debug"):
            candidate = target / profile / "hecate-node.exe"
            if candidate.is_file():
                node_binary = candidate
                break
    if not running and (node_binary is None or not node_binary.is_file()):
        raise SystemExit("no hecate-node binary: build it or pass --node")

    bank = Path(args.bank)
    tasks = json.loads(bank.read_text(encoding="utf-8"))["tareas"]
    judge, judge_name = _load_judge(tasks)
    if args.limit:
        seen: dict[str, int] = {}
        kept = []
        for task in tasks:
            seen[task["categoria"]] = seen.get(task["categoria"], 0) + 1
            if seen[task["categoria"]] <= args.limit:
                kept.append(task)
        tasks = kept

    logs = Path(args.logs) if args.logs else Path(args.out).resolve().parent
    logs.mkdir(parents=True, exist_ok=True)
    processes: list[subprocess.Popen[bytes]] = []
    handles: list[Any] = []

    def spawn(name: str, command: list[str]) -> subprocess.Popen[bytes]:
        log = (logs / f"measure-tissue-{name}.log").open("wb")
        handles.append(log)
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        processes.append(process)
        return process

    try:
        front: dict[str, str] = dict(running)
        if not running:
            # 1 · one engine per cell.
            for cell in cells:
                cell["engine_port"] = str(_free_port())
                process = spawn(
                    f"engine-{cell['name']}",
                    [
                        str(ENGINE),
                        "-m",
                        cell["path"],
                        "--host",
                        "127.0.0.1",
                        "--port",
                        cell["engine_port"],
                        "-ngl",
                        str(args.gpu_layers),
                        "-c",
                        str(CONTEXT),
                        "--parallel",
                        "1",
                    ],
                )
                _wait(
                    f"http://127.0.0.1:{cell['engine_port']}/health",
                    f"engine {cell['name']}",
                    240,
                    process,
                )
                print(f"engine up: {cell['name']} on {cell['engine_port']}", flush=True)

            def node(name: str, cell: dict[str, str], extra: list[str]) -> str:
                ingress = _free_port()
                process = spawn(
                    f"node-{name}",
                    [
                        str(node_binary),
                        "serve",
                        "--node-id",
                        name,
                        "--model",
                        cell["name"],
                        "--listen",
                        f"127.0.0.1:{_free_port()}",
                        "--ingress",
                        f"127.0.0.1:{ingress}",
                        "--layers",
                        "0-11",
                        "--no-guard",
                        "--no-discovery",
                        "--backend",
                        "llama_cpp",
                        "--backend-endpoint",
                        f"http://127.0.0.1:{cell['engine_port']}",
                        "--ingress-max-tokens",
                        str(CEILING),
                        "--role",
                        cell["role"],
                        *extra,
                    ],
                )
                _wait(f"http://127.0.0.1:{ingress}/health", f"node {name}", 60, process)
                return f"http://127.0.0.1:{ingress}"

            # 2 · one node per cell that is not the first.
            seeds: list[str] = []
            for cell in cells[1:]:
                url = node(cell["name"], cell, [])
                seeds += [
                    "--ingress-seed",
                    f"{cell['name']}={url},{cell['name']},role:{cell['role']}",
                ]
            # 3 · three front nodes on the first cell: same engine, same peers, one flag apart.
            # The plain tissue nodes ask every cell that qualifies; the `-floor` ones leave out a
            # cell checked below half of the best. They exist only when the tissue is calibrated:
            # without checked answers no cell has a competence and the floor does nothing.
            variants: dict[str, list[str]] = {"off": [], "choose": [], "synthesize": []}
            if args.calibrate:
                variants["choose-floor"] = ["--tissue-floor", "0.5"]
                variants["synthesize-floor"] = ["--tissue-floor", "0.5"]
            front = {
                name: node(
                    f"{cells[0]['name']}",
                    cells[0],
                    ["--tissue", name.removesuffix("-floor"), *extra, *seeds],
                )
                for name, extra in variants.items()
            }
        print(f"nodes up: {front}", flush=True)

        # 4 · every task, every arm.
        direct = [f"cell:{cell['name']}" for cell in cells] + ["tissue:choose", "tissue:synthesize"]
        steps = [f"cell-steps:{cell['name']}" for cell in cells] + [
            "tissue-steps:choose",
            "tissue-steps:synthesize",
        ]
        if args.calibrate:
            steps += ["tissue-steps:choose-floor", "tissue-steps:synthesize-floor"]
        arms = {"all": direct + steps, "direct": direct, "steps": steps}[args.arms]
        # With nodes somebody else started, only the arms that have a node are asked.
        arms = [arm for arm in arms if arm.startswith("cell") or arm.partition(":")[2] in front]
        if args.resample:
            # The control at equal cost, for the cells named (default: every cell).
            wanted = {name.strip() for name in args.resample_cells.split(",") if name.strip()}
            arms += [
                f"cell-resampled:{cell['name']}"
                for cell in cells
                if not wanted or cell["name"] in wanted
            ]
        if args.only:
            # A replication declares its one arm before the bank is asked: the other tissue
            # arms are not run, so that nothing is chosen afterwards among several.
            named = {name.strip() for name in args.only.split(",") if name.strip()}
            arms = [arm for arm in arms if arm.startswith("cell") or arm.partition(":")[2] in named]
            if named == {"none"}:
                pass
            elif not any(arm.startswith("tissue") for arm in arms):
                raise SystemExit(f"--only {args.only}: no such tissue arm")
        # 3b · the tissue is taught, on another bank, which of its cells get things right.
        calibration: dict[str, Any] = {}
        if args.calibrate:
            taught = json.loads(Path(args.calibrate).read_text(encoding="utf-8"))["tareas"]
            measured_prompts = {task["prompt"] for task in tasks}
            if any(task["prompt"] in measured_prompts for task in taught):
                raise SystemExit(
                    "--calibrate shares tasks with --bank: that is showing the answers"
                )
            if args.calibrate_per_family:
                seen_families: dict[str, int] = {}
                first: list[dict[str, Any]] = []
                for task in taught:
                    seen_families[task["categoria"]] = seen_families.get(task["categoria"], 0) + 1
                    if seen_families[task["categoria"]] <= args.calibrate_per_family:
                        first.append(task)
                taught = first
            paid = 0
            began = time.monotonic()
            for position, task in enumerate(taught, 1):
                body = {
                    "prompt": task["prompt"].removesuffix(DIRECT_SUFFIX) + STEPS_SUFFIX,
                    "max_tokens": CEILING,
                    "referencia": str(task["answer"]),
                }
                for mode in (name for name in front if name != "off"):
                    _, reply = _post(f"{front[mode]}/v1/completions", body)
                    paid += int((reply.get("tissue") or {}).get("generations", 0))
                if position % 20 == 0 or position == len(taught):
                    print(
                        f"calibrated {position}/{len(taught)}, {time.monotonic() - began:.0f} s",
                        flush=True,
                    )
            learnt = {}
            for mode in (name for name in front if name != "off"):
                _, health = _get(f"{front[mode]}/health", timeout=10)
                with_report = json.loads(health or "{}")
                learnt[mode] = ((with_report.get("tissue") or {}).get("composition") or {}).get(
                    "competence"
                )
            calibration = {
                "bank": Path(args.calibrate).as_posix(),
                "tasks": len(taught),
                "generations": paid,
                "seconds": round(time.monotonic() - began, 1),
                "competence_learnt": learnt,
            }
            print(
                json.dumps(calibration["competence_learnt"]["choose"], ensure_ascii=False),
                flush=True,
            )

        rows: list[dict[str, Any]] = []
        generations = dict.fromkeys(arms, 0)
        started = time.monotonic()
        for position, task in enumerate(tasks, 1):
            for arm in arms:
                kind, _, which = arm.partition(":")
                body: dict[str, Any] = {"prompt": task["prompt"], "max_tokens": MAX_TOKENS}
                if kind in {"cell", "cell-steps", "cell-resampled"}:
                    body["model_id"] = which
                    url = front["off"]
                else:
                    url = front[which]
                if kind.endswith("-steps") or kind == "cell-resampled":
                    body["prompt"] = task["prompt"].removesuffix(DIRECT_SUFFIX) + STEPS_SUFFIX
                    body["max_tokens"] = CEILING
                if kind == "cell-resampled":
                    # The same cell, asked several times with sampling: what a tissue costs,
                    # spent on one cell. Its answer is the one it gives most often.
                    body["model_id"] = which
                    url = front["off"]
                    drawn: list[str] = []
                    status, reply = 0, {}
                    for draw in range(args.resample):
                        body["temperature"] = RESAMPLE_TEMPERATURE
                        body["seed"] = draw + 1
                        status, reply = _post(f"{url}/v1/completions", body)
                        if status == 200:
                            drawn.append(_conclusion(str(reply.get("text") or "")))
                    text = most_frequent(drawn) if drawn else ""
                    status = 200 if drawn else status
                    report: dict[str, Any] = {"composition": f"most frequent of {len(drawn)}"}
                    paid = args.resample
                else:
                    status, reply = _post(f"{url}/v1/completions", body)
                    text = str(reply.get("text") or "")
                    if kind.endswith("-steps"):
                        text = _conclusion(text)
                    report = reply.get("tissue") or {}
                    paid = int(report.get("generations", 1 if status == 200 else 0))
                generations[arm] += paid
                rows.append(
                    {
                        "task": task["id"],
                        "category": task["categoria"],
                        "arm": arm,
                        "status": status,
                        "hit": bool(status == 200 and judge(task, text)),
                        "text": text,
                        "tokens": reply.get("tokens"),
                        "confidence": reply.get("confianza"),
                        "latency_ms": reply.get("latency_ms"),
                        "served_by": reply.get("served_by"),
                        "composition": report.get("composition"),
                        "distinct_answers": report.get("distinct_answers"),
                        "synthesizer": (report.get("synthesizer") or {}).get("node"),
                        "generations": paid,
                    }
                )
            if position % 10 == 0 or position == len(tasks):
                elapsed = time.monotonic() - started
                print(f"{position}/{len(tasks)} tasks, {elapsed:.0f} s", flush=True)
    finally:
        for process in reversed(processes):
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
        for handle in handles:
            handle.close()

    # 5 · the figures.
    by_task: dict[str, dict[str, bool]] = {}
    for row in rows:
        by_task.setdefault(row["task"], {})[row["arm"]] = row["hit"]
    categories = sorted({task["categoria"] for task in tasks})
    category_of = {task["id"]: task["categoria"] for task in tasks}
    # The cells as a tissue is compared with them: asked once. A cell asked several times is a
    # control, reported beside them and never taken for "the best cell".
    cell_arms = [arm for arm in arms if arm.startswith("cell") and "resampled" not in arm]

    def hits(arm: str, category: str | None = None) -> int:
        return sum(
            1
            for task, result in by_task.items()
            if result.get(arm) and (category is None or category_of[task] == category)
        )

    union = sum(1 for result in by_task.values() if any(result.get(arm) for arm in cell_arms))
    best = max(cell_arms, key=hits)
    paired = {}
    for arm in (arm for arm in arms if arm.startswith("tissue")):
        only_tissue = sorted(t for t, r in by_task.items() if r.get(arm) and not r.get(best))
        only_cell = sorted(t for t, r in by_task.items() if r.get(best) and not r.get(arm))
        compositions: dict[str, int] = {}
        for row in rows:
            if row["arm"] == arm:
                key = str(row["composition"])
                compositions[key] = compositions.get(key, 0) + 1
        paired[arm] = {
            "hits": hits(arm),
            "best_cell": best,
            "best_cell_hits": hits(best),
            "difference": hits(arm) - hits(best),
            "only_tissue": only_tissue,
            "only_best_cell": only_cell,
            "sign_test_p": round(_sign_test(len(only_tissue), len(only_cell)), 4),
            "captured_of_union": f"{hits(arm)}/{union}",
            "composition": compositions,
            "generations": generations[arm],
            "generations_per_task": round(generations[arm] / max(1, len(tasks)), 2),
        }
    summary = {
        "_about": "the tissue against its cells, asked through the running nodes",
        "_generated_by": "python scripts/measure-tissue.py " + " ".join(sys.argv[1:]),
        "bank": bank.resolve().relative_to(ROOT).as_posix()
        if bank.resolve().is_relative_to(ROOT)
        else str(bank),
        "tasks": len(tasks),
        "judge": judge_name,
        "contract": {
            "max_tokens": MAX_TOKENS,
            "ceiling_for_steps_and_synthesis": CEILING,
            "context": CONTEXT,
            "temperature": "greedy",
        },
        "node_binary": str(node_binary),
        "cells": [
            {
                "name": c["name"],
                "role": c["role"],
                "gguf": Path(c["path"]).name if c["path"] else None,
            }
            for c in cells
        ],
        "hits": {arm: hits(arm) for arm in arms},
        "hits_by_category": {c: {arm: hits(arm, c) for arm in arms} for c in categories},
        "union_of_the_cells": union,
        "solved_by_no_cell": len(tasks) - union,
        "generations": generations,
        "calibration": calibration,
        "tissue_against_best_cell": paired,
        "seconds": round(time.monotonic() - started, 1),
        "rows": rows,
    }
    Path(args.out).write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=1)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
