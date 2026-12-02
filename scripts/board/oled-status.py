#!/usr/bin/env python3
"""What a board is doing, on the small display wired to its I2C pins.

A cell on a board has no screen. This shows, on a 128x64 SSD1306 display (the common 0.96"
module, address 0x3c), a check of the system when it starts and then, page after page, what a
person standing in front of it wants to know: its name and address, how loaded and how hot it
is, what its accelerator did in the last minute, which processes hold its memory, and whether
the cell of the tissue is answering. While the cell answers a question the display stays on
the page of the load and says so.

    sudo python3 oled-status.py --bus 7            # the pages, until stopped
    sudo python3 oled-status.py --bus 7 --once     # the check, once, also printed
    python3 oled-status.py --print                 # the same text without a display
    python3 oled-status.py --png DIR               # every page as a picture, without a display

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
from collections import deque
from pathlib import Path
from typing import Any

WIDTH, HEIGHT, LINE = 128, 64, 12
# Many of these displays are of two colours: the sixteen rows at the top are one, the rest
# another. The first line of a page is its head and is kept inside those sixteen rows.
HEAD = 16
ROWS = 1 + (HEIGHT - HEAD) // LINE
COLUMNS = 21
# How often the page is drawn again, and how many looks at the accelerator are kept: a minute.
TICK = 0.5
HISTORY = 120
# A letter of the font every page is written in is this wide.
LETTER = 6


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
    return max(0, min(100, round(100 * (1 - (idle - was_idle) / spent)))) if spent > 0 else 0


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


def processes(most: int = 4) -> list[tuple[str, int]]:
    """The processes that hold most memory: their names and the MiB each holds."""
    found = []
    for status in Path("/proc").glob("[0-9]*/status"):
        name, held = "", 0
        for line in read(str(status)).splitlines():
            if line.startswith("Name:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("VmRSS:"):
                held = int(line.split()[1]) // 1024
                break
        if name and held:
            found.append((name, held))
    return sorted(found, key=lambda process: -process[1])[:most]


def health(door: str) -> dict[str, Any] | None:
    """What the cell of the tissue says at its door, or nothing when it does not answer."""
    try:
        with urllib.request.urlopen(door + "/health", timeout=2) as reply:
            said = json.loads(reply.read().decode("utf-8", "replace"))
    except (OSError, ValueError):
        return None
    return said if isinstance(said, dict) else {}


def cell_line(said: dict[str, Any] | None) -> tuple[bool, str]:
    """Whether the cell answers, and what it says of itself in one line."""
    if said is None:
        return False, "cell: not running"
    if not said:
        return False, "cell: no health"
    tissue = said.get("tissue")
    cells = tissue.get("cells") if isinstance(tissue, dict) else None
    count = len(cells) if isinstance(cells, list) else cells
    words = ["cell: up", str(said.get("version") or ""), f"n={count}" if count is not None else ""]
    return True, " ".join(word for word in words if word)


def cell(door: str) -> tuple[bool, str]:
    """Whether the cell of the tissue answers at its door, and what it says of itself."""
    return cell_line(health(door))


def check(door: str) -> list[tuple[str, bool, str]]:
    """The system, looked at once: what is checked, whether it is well, and a word on it."""
    lines: list[tuple[str, bool, str]] = []
    here = address()
    lines.append(("net", here != "no network", here))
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


class State:
    """What the pages show, looked at as often as each thing changes and no more often."""

    def __init__(self, door: str) -> None:
        self.door = door
        self._last: list[int] = []
        self._kept: dict[str, tuple[float, Any]] = {}
        self.cpu = 0
        self.acc: int | None = None
        self.history: deque[int] = deque(maxlen=HISTORY)
        self.look()

    def _every(self, name: str, seconds: float, find: Any) -> Any:
        at, value = self._kept.get(name, (-1e9, None))
        if time.monotonic() - at >= seconds:
            value = find()
            self._kept[name] = (time.monotonic(), value)
        return value

    def look(self) -> None:
        """One look at what moves fast: the processor and the accelerator."""
        self.cpu = processor(self._last)
        self.acc = accelerator()
        self.history.append(self.acc or 0)

    @property
    def health(self) -> dict[str, Any] | None:
        return self._every("health", 1.0, lambda: health(self.door))

    @property
    def busy(self) -> bool:
        """Whether the cell is answering a question now, by what it says."""
        said = self.health
        return bool(said) and int((said or {}).get("in_flight") or 0) > 0

    @property
    def power(self) -> str:
        def find() -> str:
            mode = run("nvpmodel", "-q").splitlines()
            return mode[0].split(":")[-1].strip() if mode and ":" in mode[0] else ""

        return str(self._every("power", 30.0, find))

    @property
    def heat(self) -> float | None:
        return self._every("heat", 2.0, hottest)

    @property
    def top(self) -> list[tuple[str, int]]:
        return list(self._every("top", 4.0, processes))

    @property
    def here(self) -> str:
        return str(self._every("address", 10.0, address))


def pages(door: str, last: list[int]) -> list[list[str]]:
    """The pages in words, for `--print`: what the display draws, without the drawing."""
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
        ["TOP", *[f"{name[:14]:<14}{held:>5}M" for name, held in processes()]],
    ]


def check_pages(found: list[tuple[str, bool, str]]) -> list[list[str]]:
    """The check as pages of the display: what is wrong first, four lines under each head."""
    worst = [line for line in found if not line[1]]
    head = "SYSTEM CHECK " + ("OK" if not worst else f"{len(worst)} BAD")
    ordered = worst + [line for line in found if line[1]]
    said = [f"{'ok ' if well else 'BAD'} {name} {word}" for name, well, word in ordered]
    under = ROWS - 1
    return [[head, *said[start : start + under]] for start in range(0, len(said), under)]


class Canvas:
    """One page being drawn: 128 by 64 points, each lit or not."""

    def __init__(self) -> None:
        from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415 - only where it is drawn

        self.image = Image.new("1", (WIDTH, HEIGHT), 0)
        self.draw = ImageDraw.Draw(self.image)
        self.font = ImageFont.load_default()

    def text(self, x: int, y: int, words: str, lit: int = 1) -> None:
        self.draw.text((x, y), words, font=self.font, fill=lit)

    def right(self, y: int, words: str, edge: int = WIDTH) -> None:
        """Words that end at `edge`."""
        self.text(edge - LETTER * len(words), y, words)

    def row(self, line: int) -> int:
        """The row a line of the body starts at: the head is line 0."""
        return 2 if line == 0 else HEAD + 1 + (line - 1) * LINE

    def head(self, title: str, sign: str, phase: int) -> None:
        """The head of a page: its title, and at its end a sign of what the cell is doing.

        `up`: a full dot. `down`: a ring that comes and goes. `busy`: three bars that move.
        """
        self.text(0, 2, title[: COLUMNS - 3])
        left, top, bottom = WIDTH - 12, 3, 12
        if sign == "busy":
            for bar in range(3):
                tall = 2 + (phase + 2 * bar) % 4 * 2
                x = left + bar * 4
                self.draw.rectangle((x, bottom - tall, x + 2, bottom), fill=1)
        elif sign == "up":
            self.draw.ellipse((left + 2, top + 1, left + 9, top + 8), fill=1)
        elif sign == "down" and phase % 2 == 0:
            self.draw.ellipse((left + 2, top + 1, left + 9, top + 8), outline=1)

    def bar(self, line: int, name: str, share: float, said: str) -> None:
        """A named measure as a bar that fills, with its figure at the end of the line."""
        y = self.row(line)
        self.text(0, y, name)
        left, right = 24, 24 + 62
        self.draw.rectangle((left, y + 2, right, y + 9), outline=1)
        full = round((right - left - 3) * max(0.0, min(1.0, share)))
        if full > 0:
            self.draw.rectangle((left + 2, y + 4, left + 1 + full, y + 7), fill=1)
        self.right(y, said)

    def graph(self, values: list[int]) -> None:
        """The last looks at a measure of 0 to 100, the newest at the right, over the body."""
        floor, top = HEIGHT - 1, HEAD + 3
        self.draw.line((0, floor, WIDTH - 1, floor), fill=1)
        for back, value in enumerate(reversed(values[-WIDTH:])):
            x = WIDTH - 1 - back
            tall = round((floor - top) * max(0, min(100, value)) / 100)
            if tall > 0:
                self.draw.line((x, floor - tall, x, floor), fill=1)
        # Half and all of it, as dotted lines the eye can measure against.
        for share in (0.5, 1.0):
            y = floor - round((floor - top) * share)
            for x in range(0, WIDTH, 4):
                self.draw.point((x, y), fill=1)


def sign_of(state: State) -> str:
    if state.health is None:
        return "down"
    return "busy" if state.busy else "up"


def draw_home(state: State, phase: int) -> Canvas:
    page = Canvas()
    page.head(socket.gethostname(), sign_of(state), phase)
    said = state.health or {}
    up, line = cell_line(state.health)
    page.text(0, page.row(1), state.here)
    page.text(0, page.row(2), f"up {uptime()}")
    page.right(page.row(2), time.strftime("%H:%M"))
    page.text(0, page.row(3), str(said.get("model") or "no model")[:COLUMNS])
    page.text(0, page.row(4), line[:COLUMNS] if up else "cell not answering")
    return page


def draw_load(state: State, phase: int) -> Canvas:
    page = Canvas()
    hot = state.heat
    heat = f"{hot:.0f}C" if hot is not None else ""
    page.head(("ANSWERING " if state.busy else "LOAD ") + heat, sign_of(state), phase)
    used, total = memory()
    page.bar(1, "cpu", state.cpu / 100, f"{state.cpu:3d}%")
    if state.acc is not None:
        page.bar(2, "acc", state.acc / 100, f"{state.acc:3d}%")
    page.bar(3, "mem", used / total if total else 0, f"{used:.1f}G")
    disk = shutil.disk_usage("/")
    page.text(0, page.row(4), f"disk {disk.free / 2**30:.0f}G")
    page.right(page.row(4), state.power[:12])
    return page


def draw_minute(state: State, phase: int) -> Canvas:
    page = Canvas()
    now = state.acc if state.acc is not None else 0
    page.head(f"ACC 60s  now {now:3d}%", sign_of(state), phase)
    page.graph(list(state.history))
    return page


def draw_top(state: State, phase: int) -> Canvas:
    page = Canvas()
    page.head("MEMORY HELD BY", sign_of(state), phase)
    for line, (name, held) in enumerate(state.top, start=1):
        page.text(0, page.row(line), name[:14])
        page.right(page.row(line), f"{held}M")
    return page


def draw_words(lines: list[str], state: State | None, phase: int) -> Canvas:
    """A page of words: its head and up to four lines.

    A line that begins `ok` or `BAD` is given a mark that can be told apart from across a
    room. With no state, while the system is first checked, the head carries no sign.
    """
    page = Canvas()
    page.head(lines[0], sign_of(state) if state else "none", phase)
    for line, words in enumerate(lines[1:ROWS], start=1):
        y = page.row(line)
        if words.startswith(("ok ", "BAD ")):
            well = words.startswith("ok ")
            if well:
                page.draw.line((1, y + 6, 3, y + 8, 8, y + 2), fill=1)
            else:
                page.draw.rectangle((0, y + 1, 9, y + 10), fill=1)
                page.text(2, y, "!", lit=0)
            page.text(14, y, words.split(" ", 1)[1].strip()[: COLUMNS - 3])
        else:
            page.text(0, y, words[:COLUMNS])
    return page


def draw_start(step: int, of: int) -> Canvas:
    """What is shown while the system is checked: the name, and how far the check has come."""
    page = Canvas()
    page.text(0, 2, "HECATE")
    page.right(2, "cell")
    page.text(0, page.row(1), socket.gethostname()[:COLUMNS])
    page.text(0, page.row(2), "checking the system")
    y = page.row(4)
    page.draw.rectangle((0, y + 1, WIDTH - 1, y + 9), outline=1)
    full = round((WIDTH - 5) * step / max(1, of))
    if full > 0:
        page.draw.rectangle((2, y + 3, 2 + full, y + 7), fill=1)
    return page


DRAWN = (draw_home, draw_load, draw_minute, draw_top)


def frame_of(image: Any, shift: int = 0) -> bytearray:
    """A picture as the display takes it: eight rows a byte, column after column."""
    pixels = image.load()
    frame = bytearray()
    for page in range(HEIGHT // 8):
        for x in range(WIDTH):
            byte = 0
            at = x - shift
            if 0 <= at < WIDTH:
                for bit in range(8):
                    byte |= (1 if pixels[at, page * 8 + bit] else 0) << bit
            frame.append(byte)
    return frame


class Display:
    """A 128x64 SSD1306 on an I2C bus."""

    def __init__(self, bus: int, at: int) -> None:
        from smbus2 import SMBus  # noqa: PLC0415 - only with a display

        self._bus, self._at = SMBus(bus), at
        # Off, clock, 64 rows, no offset, charge pump on, horizontal addressing, the panel's
        # own wiring, a low contrast so that a page that stays does not burn in, on.
        for command in (0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40, 0x8D, 0x14, 0x20, 0x00,
                        0xA1, 0xC8, 0xDA, 0x12, 0x81, 0x40, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6,
                        0xAF):  # fmt: skip
            self._bus.write_byte_data(self._at, 0x00, command)

    def send(self, image: Any, shift: int = 0) -> None:
        """Shows a picture, moved `shift` points to the right.

        A page that stays is moved a point now and then, so that no point of the panel is
        lit for ever.
        """
        frame = frame_of(image, shift)
        window = [0x21, 0, WIDTH - 1, 0x22, 0, HEIGHT // 8 - 1]
        self._bus.write_i2c_block_data(self._at, 0x00, window)
        for start in range(0, len(frame), 32):
            self._bus.write_i2c_block_data(self._at, 0x40, list(frame[start : start + 32]))

    def slide(self, old: Any, new: Any, steps: int = 4) -> None:
        """The next page comes in from the right and pushes the one that was there out."""
        from PIL import Image  # noqa: PLC0415

        for step in range(1, steps + 1):
            moved = WIDTH * step // steps
            both = Image.new("1", (WIDTH, HEIGHT), 0)
            both.paste(old, (-moved, 0))
            both.paste(new, (WIDTH - moved, 0))
            self.send(both)

    def off(self) -> None:
        self._bus.write_byte_data(self._at, 0x00, 0xAE)


def pictures(folder: Path, door: str) -> int:
    """Every page as a picture four times its size, in the two colours of the common panel."""
    from PIL import Image  # noqa: PLC0415

    folder.mkdir(parents=True, exist_ok=True)
    state = State(door)
    # A minute that has something in it, so that the graph is seen as it will be.
    for look in range(HISTORY):
        state.history.append(round(50 + 45 * ((look * 37) % 100 - 50) / 50) if look > 40 else 3)
    found = check_pages(check(door))
    drawn = [("start", draw_start(3, 7))]
    drawn += [(draw.__name__.removeprefix("draw_"), draw(state, 1)) for draw in DRAWN]
    drawn += [(f"check{n}", draw_words(page, state, 1)) for n, page in enumerate(found)]
    bad = ["SYSTEM CHECK 1 BAD", "BAD cell not running", "ok net 10.0.0.7", "ok heat 45C"]
    drawn.append(("check-bad", draw_words(bad, None, 0)))
    for name, page in drawn:
        seen = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        lit = page.image.load()
        out = seen.load()
        for y in range(HEIGHT):
            for x in range(WIDTH):
                if lit[x, y]:
                    out[x, y] = (255, 214, 10) if y < HEAD else (70, 200, 255)
        seen.resize((WIDTH * 4, HEIGHT * 4), Image.NEAREST).save(folder / f"{name}.png")
        print(folder / f"{name}.png")
    return 0


def main() -> int:  # noqa: PLR0912, PLR0915 - the loop of the display, read from top to bottom
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bus", type=int, default=7, help="the I2C bus the display is on")
    parser.add_argument("--address", type=lambda raw: int(raw, 0), default=0x3C)
    parser.add_argument("--door", default="http://127.0.0.1:8080", help="the cell's door")
    parser.add_argument("--every", type=float, default=5.0, help="seconds a page stays")
    parser.add_argument("--once", action="store_true", help="the check, once, and leave it shown")
    parser.add_argument("--print", action="store_true", dest="say", help="no display: print")
    parser.add_argument("--png", type=Path, help="no display: every page as a picture, there")
    args = parser.parse_args()
    if args.png:
        return pictures(args.png, args.door)
    if args.say:
        found = check_pages(check(args.door))
        print("\n--\n".join("\n".join(page) for page in found))
        for page in pages(args.door, []):
            print("--\n" + "\n".join(line for line in page if line))
        return 0
    display = Display(args.bus, args.address)
    for step in range(3):
        display.send(draw_start(step, 3).image)
    found = check_pages(check(args.door))
    display.send(draw_start(3, 3).image)
    for page in found:
        display.send(draw_words(page, None, 0).image)
        time.sleep(args.every)
    if args.once:
        print("\n--\n".join("\n".join(page) for page in found))
        return 0
    state = State(args.door)
    turn, phase = 0, 0
    checked = shown_since = time.monotonic()
    before: Any = None
    try:
        while True:
            # The check comes round again among the pages, so a fault shows without a restart;
            # it is made again once a minute, not at every page.
            if time.monotonic() - checked > 60:
                found, checked = check_pages(check(args.door)), time.monotonic()
            state.look()
            busy = state.busy
            count = len(DRAWN) + len(found)
            if not busy and time.monotonic() - shown_since >= args.every:
                turn, shown_since = turn + 1, time.monotonic()
            at = turn % count
            # While the cell answers, the page shown is the one of the load.
            if busy:
                page = draw_load(state, phase)
            elif at < len(DRAWN):
                page = DRAWN[at](state, phase)
            else:
                page = draw_words(found[at - len(DRAWN)], state, phase)
            try:
                changed = before is not None and before[0] != (busy, at)
                if changed:
                    display.slide(before[1], page.image)
                display.send(page.image, shift=turn % 3)
                before = ((busy, at), page.image)
            except OSError:
                # A fault on the bus is not the end of the display: it is opened again.
                time.sleep(2)
                with contextlib.suppress(OSError):
                    display = Display(args.bus, args.address)
            phase += 1
            time.sleep(TICK)
    except KeyboardInterrupt:
        with contextlib.suppress(OSError):
            display.off()
    return 0


if __name__ == "__main__":
    if os.name != "posix" and not {"--print", "--png"} & set(sys.argv):
        raise SystemExit("a display on an I2C bus is looked for on a Linux board")
    raise SystemExit(main())
