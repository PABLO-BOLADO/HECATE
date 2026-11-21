#!/usr/bin/env python3
"""The process that learns beside one cell: its own data in, adapters across, round after round.

`hecate-node up --learn <file>` starts it. In every round it trains an adapter on the cell's own
file, leaves it where the node hands it to the cell's peers, asks the node for the adapters the
peers published, averages them with its own, and writes the result in the form the engine
loads; the node's `up` starts the engine again with it. The vision's point 13: every cell
learns locally, the tissue merges what was learnt, and the data never leaves its machine.

What this process reads: the cell's own file. What it sends: nothing; the node serves the
adapter it leaves in `published/`. What it receives: adapters, never data.

    python scripts/federated-cell.py --data mine.json --dir ~/.hecate/a-learning \\
        --node http://127.0.0.1:8080 --rounds 20 --passes 2
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WEIGHTS = "adapter_model.safetensors"
CONFIG = "adapter_config.json"
OK = 200


def _steps() -> Any:
    """The steps of `federated-adapters.py`: one way of training and of merging, not two."""
    spec = importlib.util.spec_from_file_location(
        "_federated_adapters", ROOT / "scripts" / "federated-adapters.py"
    )
    if spec is None or spec.loader is None:
        raise SystemExit("scripts/federated-adapters.py cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def get(url: str, seconds: int) -> tuple[int, dict[str, Any]]:
    headers = {}
    token = os.environ.get("HECATE_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=seconds) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as error:
        return error.code, {}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return 0, {}


def publish(local: Path, published: Path, turn: int) -> None:
    """Leaves the adapter of a round where the node serves it.

    The round is written last, and taken away first: a peer never reads the weights of one
    round under the number of another.
    """
    published.mkdir(parents=True, exist_ok=True)
    (published / "round.txt").unlink(missing_ok=True)
    for name in (WEIGHTS, CONFIG):
        staged = published / (name + ".new")
        shutil.copyfile(local / name, staged)
        staged.replace(published / name)
    (published / "round.txt").write_text(str(turn), "utf-8")


def keep(adapter: dict[str, Any], directory: Path) -> Path:
    """Writes an adapter a peer published as a directory the merge can read."""
    name = "".join(c if c.isalnum() or c in "-_" else "-" for c in str(adapter.get("node")))
    target = directory / "peers" / name
    target.mkdir(parents=True, exist_ok=True)
    (target / WEIGHTS).write_bytes(base64.b64decode(adapter["weights"]))
    (target / CONFIG).write_text(str(adapter["config"]), "utf-8")
    return target


def ready(adapters: list[dict[str, Any]], turn: int, known: set[str]) -> bool:
    """Whether every peer that learns has published this round.

    At least one, and all those seen in an earlier round.
    """
    at_round = {str(a.get("node")) for a in adapters if int(a.get("round") or 0) >= turn}
    return bool(at_round) and known <= at_round


def peers_of(node: str, turn: int, known: set[str], patience: int) -> list[dict[str, Any]]:
    """The adapters the peers published for this round, once they all have.

    What there is, when the patience runs out.
    """
    waited_from = time.monotonic()
    found: list[dict[str, Any]] = []
    while time.monotonic() - waited_from < patience:
        status, reply = get(f"{node.rstrip('/')}/v1/adapter/peers", 180)
        found = list(reply.get("adapters") or []) if status == OK else []
        if ready(found, turn, known):
            break
        time.sleep(5)
    return [a for a in found if int(a.get("round") or 0) >= turn]


def self_test() -> int:
    """What can be checked without a model or a node."""
    a = {"node": "a", "round": 3}
    b = {"node": "b", "round": 2}
    assert ready([a], 3, set())
    assert not ready([b], 3, set()), "a peer still at an earlier round"
    assert not ready([a], 3, {"a", "b"}), "a peer seen before has not published this round"
    assert ready([a, {"node": "b", "round": 3}], 3, {"a", "b"})
    assert not ready([], 1, set()), "nobody has published yet"
    import tempfile  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as raw:
        local, published = Path(raw) / "local", Path(raw) / "published"
        local.mkdir()
        (local / WEIGHTS).write_bytes(b"weights")
        (local / CONFIG).write_text("{}", "utf-8")
        publish(local, published, 4)
        assert (published / "round.txt").read_text("utf-8") == "4"
        assert (published / WEIGHTS).read_bytes() == b"weights"
        kept = keep(
            {"node": "peer/1", "config": "{}", "weights": base64.b64encode(b"w").decode()},
            Path(raw),
        )
        assert kept.name == "peer-1" and (kept / WEIGHTS).read_bytes() == b"w"  # noqa: PT018
    print("self-test: ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", help="the cell's own file: read here and nowhere else")
    parser.add_argument("--dir", help="where the cell keeps what it learns")
    parser.add_argument("--node", help="the door of the cell's own node")
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--passes", type=int, default=2)
    parser.add_argument("--rank", type=int, default=8)
    parser.add_argument("--patience", type=int, default=1800, help="seconds to wait for the peers")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    steps = _steps()
    directory = Path(args.dir)
    local, merged, published = directory / "local", directory / "merged", directory / "published"
    current = directory / "current.gguf"
    known: set[str] = set()
    for turn in range(1, args.rounds + 1):
        start = merged if (merged / WEIGHTS).is_file() else None
        steps.train(Path(args.data), local, start, args.passes, args.rank)
        publish(local, published, turn)
        peers = peers_of(args.node, turn, known, args.patience)
        known |= {str(peer.get("node")) for peer in peers}
        steps.merge([local, *(keep(peer, directory) for peer in peers)], merged)
        staged = directory / "current.new.gguf"
        steps.to_gguf(merged, staged)
        staged.replace(current)
        print(
            f"round {turn}: merged with {len(peers)} peer(s) {sorted(known)}; the engine takes it",
            flush=True,
        )
    (directory / "done.txt").write_text(str(args.rounds), "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
