#!/usr/bin/env python3
"""What a board is doing, on the small display wired to its I2C pins.

A cell on a board has no screen. This shows, on a 128x64 SSD1306 display (the common 0.96"
module, address 0x3c), a check of the system when it starts and then, page after page, what a
person standing in front of it wants to know: its name and address, how loaded and how hot it
is, its memory and disk, and whether the cell of the tissue is answering.

    sudo python3 oled-status.py --bus 7            # the pages, until stopped
    sudo python3 oled-status.py --bus 7 --once     # the check, once, also printed
    python3 oled-status.py --print                 # the same text without a display

It needs `python3-smbus2` and `python3-pil`. Nothing here names a maker of the board: what a
file of the system does not say is left out of the page.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

WIDTH, HEIGHT, LINE = 128, 64, 12
# Many of these displays are of two colours: the sixteen rows at the top are one, the rest
# another. The first line of a page is its head and is kept inside those sixteen rows.
HEAD = 16
ROWS = 1 + (HEIGHT - HEAD) // LINE
COLUMNS = 21


def read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def run(*command: str) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip()


def address() -> str:
    """The address this machine has on its network, without sending anything."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            return str(probe.getsockname()[0])
        except OSError:
            return "no network"


def uptime() -> str:
    seconds = int(float((read("/proc/uptime") or "0").split()[0]))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h {rest // 60}m" if days else f"{hours}h {rest // 60}m"


def memory() -> tuple[float, float]:
    """Memory in use and in all, in GiB."""
    fields = {}
    for line in read("/proc/meminfo").splitlines():
        name, _, rest = line.partition(":")
        fields[name] = int(rest.split()[0]) if rest.split() else 0
    total = fields.get("MemTotal", 0) / 1048576
    return total - fields.get("MemAvailable", 0) / 1048576, total


def processor(last: list[int]) -> int:
    """Share of the processor in use since the last call, in hundredths."""
    stat = read("/proc/stat").splitlines()
    numbers = [int(n) for n in stat[0].split()[1:8] if n.isdigit()] if stat else []
    if len(numbers) < 5:
        return 0
    idle, total = numbers[3] + numbers[4], sum(numbers)
    was_idle, was_total = [*last, 0, 0][:2]
    last[:] = [idle, total]
    spent = total - was_total
    return round(100 * (1 - (idle - was_idle) / spent)) if spent > 0 else 0


def hottest() -> float | None:
    """The hottest of the thermal zones, in degrees.

    A zone that is an estimate made for the fan, and not a place that is measured, is left out.
    """
    found = []
    for zone in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        raw = read(str(zone))
        if "est" in read(str(zone.parent / "type")).lower():
            continue
        if raw.lstrip("-").isdigit() and 0 < int(raw) < 150_000:
            found.append(int(raw) / 1000)
    return max(found) if found else None


def accelerator() -> int | None:
    """Load of the accelerator in hundredths, where the system publishes it."""
    for pattern in ("platform/bus@0/*.gpu/load", "platform/*.gpu/load", "gpu.0/load"):
        for path in Path("/sys/devices").glob(pattern):
            raw = read(str(path))
            if raw.isdigit():
                return round(int(raw) / 10)
    return None


def cell(door: str) -> tuple[bool, str]:
    """Whether the cell of the tissue answers at its door, and what it says of itself."""
    try:
        with urllib.request.urlopen(door + "/health", timeout=2) as reply:
            health = json.loads(reply.read().decode("utf-8", "replace"))
    except (OSError, ValueError):
        return False, "cell: not running"
    if not isinstance(health, dict):
        return False, "cell: no health"
    tissue = health.get("tissue")
    cells = tissue.get("cells") if isinstance(tissue, dict) else None
    count = len(cells) if isinstance(cells, list) else cells
    version = health.get("version") or ""
    return True, f"cell: up {version} n={count}" if count is not None else f"cell: up {version}"


def check(door: str) -> list[tuple[str, bool, str]]:
    """The system, looked at once: what is checked, whether it is well, and a word on it."""
    lines: list[tuple[str, bool, str]] = []
    here = address()
    lines.append(("network", here != "no network", here))
    # Asked through a command that is given five seconds: a resolver that does not answer
    # must not hold the display.
    resolves = bool(run("getent", "hosts", "ports.ubuntu.com"))
    lines.append(("names", resolves, "resolve" if resolves else "no DNS"))
    disk = shutil.disk_usage("/")
    lines.append(("disk", disk.free > 5 * 2**30, f"{disk.free / 2**30:.0f}G free"))
    used, total = memory()
    lines.append(("memory", total - used > 0.5, f"{total - used:.1f}G free"))
    hot = hottest()
    # A board that says nothing of its heat is not a board that is well.
    lines.append(
        ("heat", hot is not None and hot < 85, f"{hot:.0f}C" if hot is not None else "unread")
    )
    synced = "yes" in run("timedatectl", "show", "-p", "NTPSynchronized", "--value")
    lines.append(("clock", synced, "synced" if synced else "not synced"))
    up, said = cell(door)
    lines.append(("cell", up, said.removeprefix("cell: ")))
    return lines


def pages(door: str, last: list[int]) -> list[list[str]]:
    used, total = memory()
    disk = shutil.disk_usage("/")
    hot = hottest()
    load = accelerator()
    mode = run("nvpmodel", "-q").splitlines()
    power = mode[0].split(":")[-1].strip() if mode and ":" in mode[0] else ""
    _, said = cell(door)
    return [
        [socket.gethostname(), address(), f"up {uptime()}", time.strftime("%d %b %H:%M"), said],
        [
            f"cpu {processor(last):3d}%" + (f"  acc {load:3d}%" if load is not None else ""),
            f"mem {used:.1f}/{total:.1f} GiB",
            f"disk {disk.free / 2**30:.0f}G free",
            f"heat {hot:.0f}C" if hot is not None else "heat ?",
            f"power {power}" if power else "",
        ],
    ]


class Display:
    """A 128x64 SSD1306 on an I2C bus."""

    def __init__(self, bus: int, at: int) -> None:
        from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415 - only with a display
        from smbus2 import SMBus  # noqa: PLC0415

        self._image, self._draw_of, self._font = Image, ImageDraw.Draw, ImageFont.load_default()
        self._bus, self._at = SMBus(bus), at
        # Off, clock, 64 rows, no offset, charge pump on, horizontal addressing, the panel's
        # own wiring, a low contrast so that a page that stays does not burn in, on.
        for command in (0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40, 0x8D, 0x14, 0x20, 0x00,
                        0xA1, 0xC8, 0xDA, 0x12, 0x81, 0x40, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6,
                        0xAF):  # fmt: skip
            self._bus.write_byte_data(self._at, 0x00, command)

    def show(self, lines: list[str], shift: int = 0) -> None:
        image = self._image.new("1", (WIDTH, HEIGHT), 0)
        draw = self._draw_of(image)
        for row, line in enumerate(lines[:ROWS]):
            down = 2 if row == 0 else HEAD + 1 + (row - 1) * LINE
            draw.text((shift % 3, down), line[:COLUMNS], font=self._font, fill=1)
        pixels = image.load()
        frame = bytearray()
        for page in range(HEIGHT // 8):
            for x in range(WIDTH):
                byte = 0
                for bit in range(8):
                    byte |= (1 if pixels[x, page * 8 + bit] else 0) << bit
                frame.append(byte)
        window = [0x21, 0, WIDTH - 1, 0x22, 0, HEIGHT // 8 - 1]
        self._bus.write_i2c_block_data(self._at, 0x00, window)
        for start in range(0, len(frame), 32):
            self._bus.write_i2c_block_data(self._at, 0x40, list(frame[start : start + 32]))

    def off(self) -> None:
        self._bus.write_byte_data(self._at, 0x00, 0xAE)


def check_pages(found: list[tuple[str, bool, str]]) -> list[list[str]]:
    """The check as pages of the display: what is wrong first, four lines under each head."""
    worst = [line for line in found if not line[1]]
    head = "SYSTEM CHECK " + ("OK" if not worst else f"{len(worst)} BAD")
    ordered = worst + [line for line in found if line[1]]
    said = [f"{'ok ' if well else 'BAD'} {name} {word}" for name, well, word in ordered]
    under = ROWS - 1
    return [[head, *said[start : start + under]] for start in range(0, len(said), under)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bus", type=int, default=7, help="the I2C bus the display is on")
    parser.add_argument("--address", type=lambda raw: int(raw, 0), default=0x3C)
    parser.add_argument("--door", default="http://127.0.0.1:8080", help="the cell's door")
    parser.add_argument("--every", type=float, default=4.0, help="seconds a page stays")
    parser.add_argument("--once", action="store_true", help="the check, once, and leave it shown")
    parser.add_argument("--print", action="store_true", dest="say", help="no display: print")
    args = parser.parse_args()
    found = check_pages(check(args.door))
    if args.say:
        print("\n--\n".join("\n".join(page) for page in found))
        for page in pages(args.door, []):
            print("--\n" + "\n".join(line for line in page if line))
        return 0
    display = Display(args.bus, args.address)
    for page in found:
        display.show(page)
        time.sleep(args.every)
    if args.once:
        print("\n--\n".join("\n".join(page) for page in found))
        return 0
    last: list[int] = []
    turn = 0
    checked = time.monotonic()
    try:
        while True:
            # The check comes round again among the pages, so a fault shows without a restart;
            # it is made again once a minute, not at every page.
            if time.monotonic() - checked > 60:
                found, checked = check_pages(check(args.door)), time.monotonic()
            shown = [*pages(args.door, last), *found]
            try:
                display.show([line for line in shown[turn % len(shown)] if line], shift=turn)
            except OSError:
                # A fault on the bus is not the end of the display: it is opened again.
                time.sleep(2)
                with contextlib.suppress(OSError):
                    display = Display(args.bus, args.address)
            turn += 1
            time.sleep(args.every)
    except KeyboardInterrupt:
        with contextlib.suppress(OSError):
            display.off()
    return 0


if __name__ == "__main__":
    if os.name != "posix" and "--print" not in sys.argv:
        raise SystemExit("a display on an I2C bus is looked for on a Linux board")
    raise SystemExit(main())
