"""A network that behaves like one, between two cells that live on the same machine.

    python scripts/bad-network.py --listen 127.0.0.1:9090 --to 127.0.0.1:8081 \
        --delay-ms 60 --jitter-ms 40 --reset-rate 0.05 --stall-rate 0.02 --stall-s 20

Everything a tissue was tested with on one machine crossed the loopback interface: no delay, no
loss, a connection that never breaks. This is a TCP relay that puts back what a real network
has. A cell is given the address of the relay as the address of its peer, and every byte between
them is held for `--delay-ms` (give or take `--jitter-ms`) in each direction. Of what travels
back to the caller, a share is cut half-way (`--reset-rate`) and another share goes silent for
`--stall-s` seconds and then breaks (`--stall-rate`), which is what a board that hangs or a cable
that is pulled looks like from the other end.

It knows nothing of HTTP. Faults are dealt from a seed, to each thing that travels back and not
to each connection: cells keep their connections open, and a relay that dealt a fault per
connection would deal a handful in a whole run. `--counts <file>` keeps a file up to date with
how many connections it relayed and how many replies it carried, cut and stalled.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import random
import sys
from pathlib import Path


def address(raw: str) -> tuple[str, int]:
    """`host:port` as a pair."""
    host, _, port = raw.rpartition(":")
    if not host or not port.isdigit():
        raise argparse.ArgumentTypeError(f"{raw!r} is not host:port")
    return host, int(port)


class Relay:
    """The relay and what it has done."""

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.rng = random.Random(args.seed)  # noqa: S311 - a repeatable network, not a secret
        self.counts = {
            "connections": 0,
            "carried": 0,
            "cut": 0,
            "stalled": 0,
            "refused_upstream": 0,
        }

    async def pump(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        *,
        faults: bool,
    ) -> None:
        """Carries bytes one way, late. With `faults`, what arrives may be cut or go silent."""
        try:
            while data := await reader.read(65536):
                delay = self.args.delay_ms + self.rng.uniform(
                    -self.args.jitter_ms, self.args.jitter_ms
                )
                await asyncio.sleep(max(0.0, delay) / 1000.0)
                # Cells keep their connections open, so a fault is dealt to each thing that
                # travels back and not to each connection: otherwise a tissue that opens four
                # connections in a run would meet four faults in it, or none.
                dealt = self.rng.random() if faults else 1.0
                if dealt < self.args.reset_rate:
                    # Cut: part of what was sent arrives, and then the connection is gone.
                    self.counts["cut"] += 1
                    writer.write(data[: max(1, len(data) // 2)])
                    with contextlib.suppress(OSError):
                        await writer.drain()
                    writer.transport.abort()
                    return
                if dealt < self.args.reset_rate + self.args.stall_rate:
                    # Silence: the connection stays open and nothing more arrives for a while.
                    self.counts["stalled"] += 1
                    await asyncio.sleep(self.args.stall_s)
                    writer.transport.abort()
                    return
                self.counts["carried"] += 1 if faults else 0
                writer.write(data)
                await writer.drain()
        except (OSError, asyncio.IncompleteReadError):
            return
        finally:
            with contextlib.suppress(OSError):
                writer.close()

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """One connection from a cell, relayed to the other."""
        self.counts["connections"] += 1
        try:
            upstream_reader, upstream_writer = await asyncio.open_connection(*self.args.to)
        except OSError:
            self.counts["refused_upstream"] += 1
            writer.transport.abort()
            return
        # The faults are on the way back to the caller: the half of an exchange a caller has
        # to survive.
        await asyncio.gather(
            self.pump(reader, upstream_writer, faults=False),
            self.pump(upstream_reader, writer, faults=True),
        )

    async def report(self) -> None:
        """Writes what the relay has done so far, every few seconds, where it can be read."""
        while True:
            await asyncio.sleep(2.0)
            if self.args.counts:
                await asyncio.to_thread(
                    Path(self.args.counts).write_text, json.dumps(self.counts), "utf-8"
                )


async def run(args: argparse.Namespace) -> Relay:
    """Serves until interrupted or until `--for-s` seconds have passed."""
    relay = Relay(args)
    server = await asyncio.start_server(relay.serve, *args.listen)
    print(f"relaying {args.listen[0]}:{args.listen[1]} -> {args.to[0]}:{args.to[1]}", flush=True)
    reporting = asyncio.create_task(relay.report())
    async with server:
        try:
            if args.for_s:
                await asyncio.sleep(args.for_s)
            else:
                await server.serve_forever()
        except asyncio.CancelledError:
            pass
    reporting.cancel()
    return relay


def main() -> int:
    """Run the relay and print what it did."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--listen", type=address, required=True, help="host:port a cell is told")
    parser.add_argument("--to", type=address, required=True, help="host:port of the real cell")
    parser.add_argument("--delay-ms", type=float, default=40.0, help="held each way (40)")
    parser.add_argument("--jitter-ms", type=float, default=20.0, help="give or take (20)")
    parser.add_argument("--reset-rate", type=float, default=0.0, help="share of connections cut")
    parser.add_argument("--stall-rate", type=float, default=0.0, help="share that go silent")
    parser.add_argument("--stall-s", type=float, default=30.0, help="how long silence lasts (30)")
    parser.add_argument("--for-s", type=float, default=0.0, help="stop after this long")
    parser.add_argument("--seed", type=int, default=20261120)
    parser.add_argument("--counts", default="", help="a file kept up to date with what it did")
    args = parser.parse_args()
    try:
        relay = asyncio.run(run(args))
    except KeyboardInterrupt:
        return 0
    print(json.dumps(relay.counts), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
